"""PDF text extraction (pypdf). Never raises; corrupt/encrypted -> ''."""

from __future__ import annotations

from pathlib import Path


def text(path: Path, max_pages: int = 3, max_chars: int = 8000) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                return ""
        parts: list[str] = []
        for page in reader.pages[:max_pages]:
            parts.append(page.extract_text() or "")
        return " ".join(parts)[:max_chars]
    except Exception:
        return ""
