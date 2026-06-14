"""
Document Processor — Ingestion Pipeline
========================================

Handles the full lifecycle of document ingestion:
  1. Extract   → Parse PDF/TXT/DOCX/CSV into raw text
  2. Chunk     → Split text into overlapping chunks (1500 chars, 200 overlap)
  3. Embed     → Generate vector embeddings via Bedrock Titan Embed v2
  4. Index     → Store vectors + metadata in FAISS (Long-Term Memory)

Supported file types:
  • PDF  — via PyPDF2
  • TXT  — direct read
  • DOCX — via python-docx
  • CSV  — via csv module (rows joined as text)
"""

import io
import os
import csv
import json
import uuid
import logging
from dataclasses import dataclass
from typing import Optional

import boto3

from .memory_long_term import DocumentChunk, LongTermMemory

logger = logging.getLogger("voice-engine")


# ─── Configuration ───────────────────────────────────────────────────────────
# EmbeddingService moved to backend/rag_engine/embeddings.py — both voice and
# RAG use the same Bedrock Titan v2 client now. Re-exported here so any
# existing `from voice_engine.document_processor import EmbeddingService`
# keeps working without changes.

from app.rag_engine.embeddings import (
    EmbeddingService,
    EMBEDDING_MODEL_ID,
    EMBEDDING_DIMENSION,
)

CHUNK_SIZE = 1500        # Characters per chunk (≈375 tokens)
CHUNK_OVERLAP = 200      # Overlap between chunks in characters


# ─── Text Extraction ─────────────────────────────────────────────────────────

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF file."""
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []

        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                pages.append(f"[Page {i + 1}]\n{text}")

        return "\n\n".join(pages)

    except ImportError:
        logger.error("[DocProcessor] PyPDF2 not installed. Cannot process PDF files.")
        raise ValueError("PDF processing not available. Install PyPDF2.")


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file."""
    try:
        from docx import Document

        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)

    except ImportError:
        logger.error("[DocProcessor] python-docx not installed. Cannot process DOCX files.")
        raise ValueError("DOCX processing not available. Install python-docx.")


def extract_text_from_csv(file_bytes: bytes) -> str:
    """Extract text from a CSV file (each row becomes a paragraph)."""
    text_content = file_bytes.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text_content))

    rows = []
    headers = None

    for i, row in enumerate(reader):
        if i == 0:
            headers = row
            continue
        if headers:
            pairs = [f"{h}: {v}" for h, v in zip(headers, row) if v.strip()]
            rows.append(", ".join(pairs))
        else:
            rows.append(", ".join(row))

    return "\n".join(rows)


def extract_text_from_txt(file_bytes: bytes) -> str:
    """Extract text from a plain text file."""
    return file_bytes.decode("utf-8", errors="replace")


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Route to the correct extractor based on file extension."""
    ext = os.path.splitext(filename)[1].lower()

    extractors = {
        ".pdf": extract_text_from_pdf,
        ".txt": extract_text_from_txt,
        ".docx": extract_text_from_docx,
        ".csv": extract_text_from_csv,
        ".md": extract_text_from_txt,
        ".json": extract_text_from_txt,
    }

    if ext not in extractors:
        raise ValueError(
            f"Unsupported file type: '{ext}'. "
            f"Supported: {', '.join(extractors.keys())}"
        )

    text = extractors[ext](file_bytes)

    if not text or not text.strip():
        raise ValueError(f"No text content could be extracted from '{filename}'")

    logger.info(f"[DocProcessor] Extracted {len(text)} chars from '{filename}' ({ext})")
    return text


# ─── Text Chunking ───────────────────────────────────────────────────────────

def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks for embedding."""
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size

        # Try to break at a sentence or paragraph boundary
        if end < len(text):
            for sep in ["\n\n", "\n", ". ", "! ", "? "]:
                last_sep = text[start:end].rfind(sep)
                if last_sep > chunk_size * 0.5:
                    end = start + last_sep + len(sep)
                    break

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        start = end - overlap

        if start >= len(text) - overlap:
            break

    logger.info(f"[DocProcessor] Split text into {len(chunks)} chunks (size={chunk_size}, overlap={overlap})")
    return chunks


# ─── Document Processor ─────────────────────────────────────────────────────

class DocumentProcessor:
    """Orchestrates the full document ingestion pipeline."""

    def __init__(
        self,
        long_term_memory: LongTermMemory,
        embedding_service: EmbeddingService,
    ):
        self.ltm = long_term_memory
        self.embedding_service = embedding_service

    def ingest_document(self, file_bytes: bytes, filename: str) -> dict:
        """Full ingestion pipeline: Extract → Chunk → Embed → Index."""
        doc_id = str(uuid.uuid4())

        logger.info(f"[DocProcessor] Starting ingestion of '{filename}' (doc_id: {doc_id[:8]}…)")

        # Step 1: Extract text
        text = extract_text(file_bytes, filename)

        # Step 2: Chunk text
        chunks = chunk_text(text)

        # Step 3: Generate embeddings
        logger.info(f"[DocProcessor] Generating embeddings for {len(chunks)} chunks...")
        embeddings = self.embedding_service.generate_embeddings(chunks)

        # Step 4: Create DocumentChunk objects with metadata
        doc_chunks = [
            DocumentChunk(
                text=chunk,
                source=filename,
                page=0,
                chunk_index=i,
                doc_id=doc_id,
            )
            for i, chunk in enumerate(chunks)
        ]

        # Step 5: Add to Long-Term Memory (FAISS index)
        total_vectors = self.ltm.add_documents(doc_chunks, embeddings)

        result = {
            "doc_id": doc_id,
            "filename": filename,
            "chunks": len(chunks),
            "characters": len(text),
            "total_vectors": total_vectors,
        }

        logger.info(
            f"[DocProcessor] ✅ Ingestion complete: '{filename}' → "
            f"{len(chunks)} chunks, {len(text)} chars"
        )

        return result

    def delete_document(self, doc_id: str) -> dict:
        """Delete a document from the index."""
        removed = self.ltm.delete_document(doc_id)
        return {
            "doc_id": doc_id,
            "chunks_removed": removed,
        }

    def list_documents(self) -> list[dict]:
        """List all ingested documents."""
        return self.ltm.list_documents()
