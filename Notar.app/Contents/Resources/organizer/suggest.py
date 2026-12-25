"""Offline tag suggestions from corpus statistics (brain mode comes later).

Document frequency of terms across note contents + filenames; terms that
appear in enough files, aren't already covered by the taxonomy, and
aren't corpus-ubiquitous become tag proposals. Proposals are always
human-approved via `tags adopt` — nothing is created automatically.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import taxonomy

WORD_RE = re.compile(r"[a-z][a-z'+-]{1,29}")
CONTENT_EXTS = {".md", ".txt", ".markdown"}
SKIP_DIRS = {".git", ".obsidian", ".Trash", "node_modules", ".venv", "__pycache__"}
STOPWORDS = set(
    """the and for with this that from have not you your are was but all can
    will one two out get got has had how what when where who why into than
    then them they its its our their there these those about after also
    been because being between both did does doing during each few more
    most other over same some such only own too very just now new like
    make made need want think know thing things time today tomorrow week
    year day days use used using file files note notes idea ideas dont
    dont im ive thats a an in on of to is it as at be by or we he she""".split()
)
SHORT_OK = {"ui", "ux", "ai", "ml", "js", "go", "r"}
MAX_DF_SHARE = 0.4  # terms in >40% of files are corpus noise, not topics


@dataclass
class Suggestion:
    term: str
    files: int
    examples: list[str] = field(default_factory=list)


def _tokens(text: str) -> set[str]:
    words = set()
    for word in WORD_RE.findall(text.lower()):
        if len(word) < 3 and word not in SHORT_OK:
            continue
        if word in STOPWORDS:
            continue
        words.add(word)
    return words


def _collect_files(roots: list[Path], max_files: int) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        base_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            if len(Path(dirpath).parts) - base_depth >= 4:
                dirnames[:] = []
            dirnames[:] = [
                d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
            ]
            for name in filenames:
                if name.startswith("~$") or name == ".DS_Store":
                    continue
                found.append(Path(dirpath) / name)
                if len(found) >= max_files:
                    dirnames[:] = []
                    break
        if len(found) >= max_files:
            break
    return found


def _config_known_terms() -> set[str]:
    """Terms already handled by config categories (keywords etc.)."""
    try:
        from . import config as cfg

        data = cfg.load()
    except Exception:
        return set()
    terms: set[str] = set()
    for spec in (data.get("categories") or {}).values():
        for value in spec.get("match_keywords", []) or []:
            terms.update(t.lower() for t in str(value).lower().split())
    return terms


def suggest(
    roots: list[Path],
    min_files: int = 3,
    top: int = 8,
    max_scan: int = 1500,
) -> tuple[list[Suggestion], int]:
    """Return ranked suggestions plus the number of files scanned."""
    known = taxonomy.known_terms() | _config_known_terms()
    doc_freq: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    scanned = 0

    for path in _collect_files(roots, max_scan):
        scanned += 1
        bag = _tokens(path.stem)  # filename always counts
        if path.suffix.lower() in CONTENT_EXTS:
            try:
                bag |= _tokens(path.read_text(errors="ignore")[:4000])
            except OSError:
                pass
        bag -= known
        for term in bag:
            doc_freq[term] += 1
            if len(examples.setdefault(term, [])) < 2:
                examples[term].append(path.name)

    total = max(scanned, 1)
    suggestions = [
        Suggestion(term, df, examples[term])
        for term, df in doc_freq.most_common()
        if df >= min_files and df / total <= MAX_DF_SHARE
    ]
    return suggestions[:top], scanned
