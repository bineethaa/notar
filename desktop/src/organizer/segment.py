"""Junkyard segmentation: one messy note -> clean single-topic segments.

Deterministic core: split at headings and blank-line blocks, merge
adjacent same-topic blocks. The brain (Phase 3 adapters) may refine
titles/tags later; coverage is ALWAYS verified: segments must
reassemble to the original body with no loss and no overlap.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass
class Segment:
    title: str
    text: str
    category: str | None = None
    confidence: float = 0.0
    why: list[str] = field(default_factory=list)


def split_frontmatter(text: str) -> tuple[str, str]:
    """Return (body, frontmatter_block_including_delimiters)."""
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            return parts[2].lstrip("\n"), "---" + parts[1].rstrip() + "\n---\n"
    return text, ""


def _raw_blocks(body: str) -> list[str]:
    """Blank-line separated chunks; separators attach to the previous
    chunk so blocks concatenate back to the body exactly."""
    blocks: list[str] = []
    current: list[str] = []
    pending_blanks: list[str] = []
    for line in body.splitlines(keepends=True):
        if line.strip() == "":
            if current:
                current.append(line)
            else:
                pending_blanks.append(line)
            continue
        if current:
            blocks.append("".join(current))
            current = []
        current.extend(pending_blanks)
        pending_blanks = []
        current.append(line)
    if current:
        blocks.append("".join(current))
    return blocks


def _match_text(text: str, categories: dict) -> tuple[str | None, float, list[str]]:
    """Keyword/tag matching for in-memory note text."""
    low = text.lower()
    best: tuple[str | None, float, list[str]] = (None, 0.0, [])
    for name, spec in categories.items():
        hits = [
            str(k).lower()
            for k in (spec.get("match_keywords", []) or [])
            if str(k).lower() in low
        ]
        fm_tags = [str(t).lower() for t in (spec.get("tags", []) or [])]
        tag_hits = [t for t in fm_tags if t in low]
        score = min(0.75, 0.55 + 0.05 * (len(hits) + len(tag_hits)))
        if hits or tag_hits:
            why = [f"keywords: {', '.join((hits + tag_hits)[:3])}"]
            if score > best[1]:
                best = (name, round(score, 2), why)
    return best


def _title_of(block_text: str) -> str:
    for line in block_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        heading = HEADING_RE.match(stripped)
        if heading:
            return heading.group(2)
        words = stripped.split()
        return " ".join(words[:8])
    return "Untitled"


def verify(body: str, segment_texts: list[str]) -> bool:
    """Segments must reassemble to the body (whitespace-normalized)."""
    norm = lambda s: "".join(s.split())
    return norm(body) == norm("".join(segment_texts))


def segment(body: str, categories: dict, ask_threshold: float = 0.6) -> list[Segment]:
    """Split a note body into topic segments (merged when same category)."""
    blocks = [b for b in _raw_blocks(body) if b.strip()]
    if not blocks:
        return []

    has_headings = any(HEADING_RE.match(b.lstrip().splitlines()[0]) for b in blocks)
    groups: list[list[str]] = []
    if has_headings:
        current: list[str] = []
        for block in blocks:
            first = block.lstrip().splitlines()[0]
            if HEADING_RE.match(first) and current:
                groups.append(current)
                current = [block]
            else:
                current.append(block)
        if current:
            groups.append(current)
    else:
        groups = [[b] for b in blocks]

    segments: list[Segment] = []
    for group in groups:
        text = "".join(group)
        category, confidence, why = _match_text(text, categories)
        segments.append(
            Segment(title=_title_of(group[0]), text=text,
                    category=category if confidence >= ask_threshold else None,
                    confidence=confidence, why=why)
        )

    # merge adjacent segments with the same category (and same None)
    merged: list[Segment] = []
    for seg in segments:
        if (
            merged
            and merged[-1].category == seg.category
            and len(merged[-1].text) + len(seg.text) < 20000
        ):
            merged[-1].text += seg.text
            merged[-1].why += seg.why
            merged[-1].confidence = max(merged[-1].confidence, seg.confidence)
        else:
            merged.append(seg)

    for seg in merged:
        if seg.title.lower() in {"untitled"} or not seg.title.strip():
            seg.title = "Untitled"
    if not verify(body, [s.text for s in merged]):
        # never lose text — fall back to one segment (no split)
        return [Segment(title=_title_of(body), text=body)]
    return merged


def slugify(title: str, taken: set[str], max_len: int = 60) -> str:
    slug = re.sub(r"[^\w\s-]", "", title).strip()
    slug = re.sub(r"[\s]+", "-", slug)[:max_len].strip("-") or "note"
    candidate, n = slug, 2
    while candidate.lower() in taken:
        candidate = f"{slug}-{n}"
        n += 1
    taken.add(candidate.lower())
    return candidate


def notes_dest_for(category: str, vault_root: Path) -> Path | None:
    """Match a category to an existing vault folder (no new folders)."""
    if not vault_root.is_dir():
        return None
    parts = [p for p in category.split("/") if p]
    existing = {d.name.lower(): d for d in vault_root.rglob("*") if d.is_dir()}
    for candidate in ("/".join(reversed(parts)), parts[-1], parts[0]):
        if candidate.lower() in existing:
            return existing[candidate.lower()]
    return None
