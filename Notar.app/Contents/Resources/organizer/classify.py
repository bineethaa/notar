"""Deterministic rules classifier: extensions, filenames, keywords, frontmatter.

Every match carries its evidence ("why") so plans are auditable line by
line. Content reading here covers plain text (md/txt); PDF/Office
extractors land in Phase 2 and plug into the same keyword path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .extract import code, get_text, image

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
FRONTMATTER_LIMIT = 600
CONTENT_LIMIT = 8000


@dataclass
class Match:
    category: str
    confidence: float
    why: list[str] = field(default_factory=list)


@dataclass
class Classification:
    best: Match | None
    matches: list[Match]
    needs_review: bool


def frontmatter_tags(path: Path) -> list[str]:
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return []
    try:
        head = path.read_text(errors="ignore")[:FRONTMATTER_LIMIT]
    except OSError:
        return []
    if not head.startswith("---") or head.count("---") < 2:
        return []
    block = head.split("---", 2)[1]
    tags: list[str] = []
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            tags.append(stripped[2:].strip().strip("\"'"))
        elif line.lower().startswith("tags:"):
            rest = line.split(":", 1)[1].strip()
            if rest.startswith("["):
                rest = rest.strip("[]")
            tags.extend(t.strip().strip("\"'") for t in rest.split(",") if t.strip())
    return tags


def _content_text(path: Path) -> str:
    return get_text(path, content_limit=CONTENT_LIMIT)


def _norm_kw(text: str) -> str:
    """Fold separators so 'business_card', 'business-card' and 'business card' match."""
    return re.sub(r"[_\-\s]+", " ", text.lower()).strip()


def classify(path: Path, categories: dict, ask_threshold: float = 0.6) -> Classification:
    name_lower = path.name.lower()
    stem_lower = path.stem.lower()
    fm_tags = frontmatter_tags(path)
    content = ""
    matches: list[Match] = []

    for cat_name, spec in categories.items():
        why: list[str] = []
        score = 0.0
        exts = [str(e).lower() for e in spec.get("match_extensions", [])]
        if path.suffix.lower() in exts:
            score = max(score, 0.9)
            why.append(f"extension {path.suffix}")
        for pattern in spec.get("match_filename", []) or []:
            try:
                if re.search(pattern, path.name):
                    score = max(score, 0.85)
                    why.append(f"filename ~ {pattern}")
            except re.error:
                continue
        keywords = [_norm_kw(str(k)) for k in spec.get("match_keywords", []) or []]
        if keywords:
            if not content:
                content = _content_text(path)
            haystack = _norm_kw(f"{path.parent.name} {path.stem} {content}")
            hits = [k for k in keywords if k and k in haystack]
            if hits:
                kw_score = min(0.75, 0.55 + 0.05 * len(hits))
                if kw_score > score:
                    score = kw_score
                why.append("keywords: " + ", ".join(hits[:3]))
        fm_hit = [
            t for t in fm_tags
            if t.lower() == cat_name.lower() or t.lower() in keywords
        ]
        if fm_hit:
            score = max(score, 0.8)
            why.append(f"frontmatter tag: {fm_hit[0]}")
        exif_spec = spec.get("match_exif")
        if exif_spec and path.suffix.lower() in image.IMAGE_SUFFIXES:
            signal = image.classify_image(path)
            if signal and (
                (exif_spec == "camera_present" and signal[0] == "photo")
                or (exif_spec == "no_camera_screen_ratio" and signal[0] == "wallpaper")
            ):
                score = max(score, 0.9 if signal[0] == "photo" else 0.85)
                why.append(signal[1])
        if score:
            matches.append(Match(cat_name, round(min(score, 0.95), 2), why))

    archive_note = code.archive_evidence(path)
    if archive_note and matches:
        matches[0].why.append(archive_note)

    matches.sort(key=lambda m: m.confidence, reverse=True)
    best = matches[0] if matches else None
    needs_review = best is None or best.confidence < ask_threshold
    return Classification(best, matches, needs_review)
