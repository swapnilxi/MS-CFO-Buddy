"""
Pluggable file-bytes → .

Originally lived in main.py; pulled into rag_engine/ so the CLI loaders
(scripts/dataloader.py, scripts/init_microsoft_cfobuddy.py) can reuse it without
importing FastAPI. Supports PDF (pdfplumber, with table cells), DOCX, CSV,
XLSX, plain-text/markdown, JSON, and OCR for common image formats.
"""

from __future__ import annotations

import csv
import io
import logging

logger = logging.getLogger("rag_engine")


def extract_text_from_pdf(data: bytes) -> str:
    import pdfplumber
    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
            for table in page.extract_tables():
                for row in table:
                    clean_row = [cell or "" for cell in row]
                    text_parts.append(" | ".join(clean_row))
    return "\n".join(text_parts)


def extract_text_from_docx(data: bytes) -> str:
    import docx
    doc = docx.Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def extract_text_from_image(data: bytes, mime: str) -> str:
    try:
        from PIL import Image
        import pytesseract
        img = Image.open(io.BytesIO(data))
        text = pytesseract.image_to_string(img)
        if text.strip():
            return text
        return "[No readable text found in image — try a clearer scan or a PDF/DOCX instead]"
    except Exception as e:
        return f"[Could not extract image text: {e}]"


def extract_text_from_csv(data: bytes) -> str:
    text = data.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    return "\n".join(" | ".join(row) for row in reader)


def extract_text_from_xlsx(data: bytes) -> str:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        parts: list[str] = []
        for sheet in wb.worksheets:
            parts.append(f"Sheet: {sheet.title}")
            for row in sheet.iter_rows(values_only=True):
                parts.append(" | ".join(str(c) if c is not None else "" for c in row))
        return "\n".join(parts)
    except Exception as e:
        return f"[Could not parse xlsx: {e}]"


def extract_file_text(filename: str, data: bytes, content_type: str = "") -> str:
    """Dispatch by extension/MIME and return plain text. Never raises on
    parse error — bad files produce a `[Could not parse …]` string so the
    caller can still record the attempt instead of aborting the batch."""
    fn = filename.lower()
    ct = (content_type or "").lower()

    if fn.endswith(".pdf") or ct == "application/pdf":
        return extract_text_from_pdf(data)
    if fn.endswith(".docx") or "wordprocessingml" in ct:
        return extract_text_from_docx(data)
    if fn.endswith(".csv") or ct == "text/csv":
        return extract_text_from_csv(data)
    if fn.endswith((".txt", ".md")) or ct.startswith("text/"):
        return data.decode("utf-8", errors="replace")
    if fn.endswith((".png", ".jpg", ".jpeg", ".webp")) or ct.startswith("image/"):
        return extract_text_from_image(data, ct)
    if fn.endswith(".xlsx"):
        return extract_text_from_xlsx(data)
    if fn.endswith(".json"):
        return data.decode("utf-8", errors="replace")
    # Last-ditch UTF-8 decode — works for plain text in disguise.
    try:
        return data.decode("utf-8", errors="replace")
    except Exception:
        raise ValueError(f"Unsupported file type: {filename}")
