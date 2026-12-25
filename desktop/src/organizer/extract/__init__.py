"""Content extraction dispatcher: turn any file into text for classification."""

from __future__ import annotations

from pathlib import Path

from . import code, image, office, pdf

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
_DOCX = {".docx"}


def get_text(path: Path, content_limit: int = 8000) -> str:
    """Best-effort text for keyword rules. Always returns a string."""
    suffix = path.suffix.lower()
    try:
        if suffix in TEXT_SUFFIXES:
            return path.read_text(errors="ignore")[:content_limit]
        if suffix == ".pdf":
            return pdf.text(path, max_chars=content_limit)
        if suffix in _DOCX:
            return office.docx_text(path, max_chars=content_limit)
    except Exception:
        return ""
    return ""


__all__ = ["code", "get_text", "image", "office", "pdf"]
