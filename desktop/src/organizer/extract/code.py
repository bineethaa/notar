"""Peek inside archives for source-code evidence (no extraction)."""

from __future__ import annotations

import zipfile
from pathlib import Path

SOURCE_SUFFIXES = (
    ".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java", ".swift",
    ".c", ".cpp", ".h", ".hpp", ".rb", ".kt", ".php",
)
MIN_SOURCES = 5


def archive_evidence(path: Path) -> str:
    """e.g. 'archive contains 42 source files' — for zips only."""
    if path.suffix.lower() != ".zip":
        return ""
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()[:500]
    except Exception:
        return ""
    sources = sum(1 for n in names if n.lower().endswith(SOURCE_SUFFIXES))
    if sources >= MIN_SOURCES:
        return f"archive contains {sources} source files"
    return ""
