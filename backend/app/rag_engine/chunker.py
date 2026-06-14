"""
Sliding-window text chunker.

Defaults match the voice_engine ingestion pipeline so a document chunked
here would land identically there: 1500-char windows with 200-char overlap.
The chunker prefers to break on natural boundaries (paragraph, sentence)
when one exists within the last half of the window — keeps semantic units
together for better retrieval.
"""

import logging

logger = logging.getLogger("rag_engine")

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split `text` into overlapping chunks suitable for embedding."""
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + size

        # Snap to the latest natural boundary in the back half of the window.
        if end < len(text):
            for sep in ("\n\n", "\n", ". ", "! ", "? "):
                last = text[start:end].rfind(sep)
                if last > size * 0.5:
                    end = start + last + len(sep)
                    break

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        start = end - overlap
        if start >= len(text) - overlap:
            break

    logger.info(f"[rag] chunked text into {len(chunks)} pieces (size={size}, overlap={overlap})")
    return chunks
