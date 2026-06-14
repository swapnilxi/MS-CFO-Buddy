"""
embedding_pipeline.py — Full Document Embedding Pipeline

This is the end-to-end pipeline that:
  1. Reads all .md knowledge documents from app/knowledge/
  2. Chunks each document using chunking.py (500 chars, 100 overlap)
  3. Embeds each chunk using embedding_model.py (BAAI/bge-small-en-v1.5)
  4. Inserts each embedded chunk into the pgvector database

This is the UPGRADED version of the basic ingestion.py.
The difference:
  - ingestion.py uses hardcoded seed_data (5 short sentences).
  - embedding_pipeline.py reads real .md files, chunks them properly,
    and stores rich metadata (source file, chunk index).

How to run:
    cd starva-be
    python -m app.embeddings.embedding_pipeline

After running, the pgvector "CFOBuddy" table will contain all the
chunked knowledge ready for semantic search by the retriever.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import List, Tuple

# ---- Project imports ----
# We use absolute imports so the script works when run as a module
# from the starva-be root:  python -m app.embeddings.embedding_pipeline

from app.embeddings.embedding_model import embed_text
from app.databases.db_postgres import insert_document, init_db
from Microsoft_cfobuddy_agent.backend.app.rag_engine.chunker import chunk_text


# ---- Configuration ----

# Path to the knowledge documents folder
KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"

# Chunking parameters
CHUNK_SIZE = 500       # max characters per chunk
CHUNK_OVERLAP = 100    # overlap between consecutive chunks


def load_documents() -> List[Tuple[str, str]]:
    """Read every .md file in the knowledge/ directory.

    Returns
    -------
    List[Tuple[str, str]]
        Each tuple is (filename, file_content).
        Only .md files are loaded; seed_data.py and others are skipped.
    """
    documents: List[Tuple[str, str]] = []

    if not KNOWLEDGE_DIR.exists():
        print(f"❌ Knowledge directory not found: {KNOWLEDGE_DIR}")
        return documents

    for filepath in sorted(KNOWLEDGE_DIR.glob("*.md")):
        content = filepath.read_text(encoding="utf-8").strip()
        if content:  # skip empty files
            documents.append((filepath.name, content))
            print(f"📄 Loaded: {filepath.name} ({len(content)} chars)")
        else:
            print(f"⚠️  Skipped (empty): {filepath.name}")

    return documents


def chunk_documents(
    documents: List[Tuple[str, str]],
) -> List[Tuple[str, str, int]]:
    """Chunk every document into smaller pieces.

    Parameters
    ----------
    documents : List[Tuple[str, str]]
        List of (filename, content) pairs from load_documents().

    Returns
    -------
    List[Tuple[str, str, int]]
        Each tuple is (source_filename, chunk_text, chunk_index).
    """
    all_chunks: List[Tuple[str, str, int]] = []

    for filename, content in documents:
        chunks = chunk_text(content, CHUNK_SIZE, CHUNK_OVERLAP)
        for idx, chunk in enumerate(chunks):
            all_chunks.append((filename, chunk, idx))
        print(f"✂️  Chunked: {filename} → {len(chunks)} chunks")

    return all_chunks


async def embed_and_store(
    chunks: List[Tuple[str, str, int]],
) -> int:
    """Embed each chunk and insert into the pgvector database.

    Parameters
    ----------
    chunks : List[Tuple[str, str, int]]
        List of (source_filename, chunk_text, chunk_index) from chunk_documents().

    Returns
    -------
    int
        Number of chunks successfully inserted.
    """
    inserted = 0

    for source, text, idx in chunks:
        try:
            # Generate the 384-dim embedding vector
            embedding = embed_text(text)

            # Store in pgvector with metadata
            await insert_document(
                content=text,
                embedding=embedding,
                metadata={
                    "source_file": source,
                    "chunk_index": idx,
                    "type": "knowledge",
                },
                source=source,
                agent_type="knowledge_base",
            )

            inserted += 1
            print(f"  ✅ [{inserted}] {source} chunk {idx}")

        except Exception as e:
            print(f"  ❌ Failed {source} chunk {idx}: {e}")

    return inserted


async def run_pipeline() -> None:
    """Execute the full embedding pipeline end-to-end.

    Steps:
      1. Initialize the database (create table/index if needed)
      2. Load all .md documents from knowledge/
      3. Chunk them into ~500 char pieces with 100 char overlap
      4. Embed each chunk and insert into pgvector
      5. Print summary
    """
    print("=" * 60)
    print("  EMBEDDING PIPELINE — Starting")
    print("=" * 60)

    # Step 1: Ensure DB schema is ready
    print("\n📦 Step 1: Initializing database...")
    await init_db()

    # Step 2: Load documents
    print("\n📂 Step 2: Loading knowledge documents...")
    documents = load_documents()
    if not documents:
        print("❌ No documents found. Nothing to embed.")
        return

    # Step 3: Chunk documents
    print("\n✂️  Step 3: Chunking documents...")
    chunks = chunk_documents(documents)
    print(f"   Total chunks to embed: {len(chunks)}")

    # Step 4: Embed and store
    print("\n🧠 Step 4: Embedding and storing chunks...")
    inserted = await embed_and_store(chunks)

    # Step 5: Summary
    print("\n" + "=" * 60)
    print(f"  PIPELINE COMPLETE")
    print(f"  Documents loaded:  {len(documents)}")
    print(f"  Chunks created:    {len(chunks)}")
    print(f"  Chunks inserted:   {inserted}")
    print("=" * 60)


# ---- Entry point ----
# Run with:  python -m app.embeddings.embedding_pipeline

if __name__ == "__main__":
    asyncio.run(run_pipeline())
