"""Office text extraction. .docx is a zip of XML — stdlib only."""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree


def docx_text(path: Path, max_chars: int = 8000) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
        root = ElementTree.fromstring(xml)
        parts = [
            node.text or ""
            for node in root.iter()
            if node.tag.endswith("}t") and node.text
        ]
        return " ".join(parts)[:max_chars]
    except Exception:
        return ""
