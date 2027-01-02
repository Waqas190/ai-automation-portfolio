"""Read text from text-based PDFs (no OCR)."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader


def extract_text_from_pdf(path: str | Path) -> str:
    """Return concatenated page text from a PDF file.

    Scanned image-only PDFs return empty or near-empty text; callers should
    treat that as out of scope for the default offline path (OCR is not included).
    """
    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        parts.append(text)
    return "\n".join(parts).strip()
