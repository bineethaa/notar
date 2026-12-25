"""Vault enrichment: read every note, tag it inside (frontmatter) and outside
(Finder tags) so the Obsidian graph and Finder cross-connect.

Idempotent via an `organizer: enriched` frontmatter marker. Every change
is recorded as {kind: "enrich", path, tags_added, previous_tags} so undo
restores the exact previous frontmatter. Never moves or splits here —
mixed notes in triage locations go through `organize`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import config as cfg
from . import review, taxonomy
from .finder_tags import read_tags
from .segment import split_frontmatter
from .tags import apply_tags

MARKER_KEY = "organizer"
ENRICH_EXCLUDE = {"junkyard", "99 archive", "01 inbox", ".obsidian", ".trash"}


def _norm(text: str) -> str:
    return re.sub(r"[_\-\s]+", " ", text.lower())


def derive_tags(text: str, tax: list[dict], min_hits: int = 1) -> list[str]:
    """Content-derived tags: a taxonomy tag fires when its keywords/aliases
    appear in the note. Returns tags sorted by evidence, capped by caller."""
    hay = _norm(text[:6000])
    scored = []
    for tag in tax:
        terms = [_norm(t) for t in [tag["name"].replace("/", " "),
                                    *tag.get("aliases", []),
                                    *tag.get("keywords", [])] if t]
        hits = sum(1 for t in set(terms) if t and t in hay)
        if hits >= min_hits:
            scored.append((hits, tag["name"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [name for _, name in scored]


def _parse_frontmatter(fm_text: str) -> tuple[dict, list[str]]:
    """Very small YAML subset: key: value lines + 'tags:' list items."""
    data: dict = {}
    lines = fm_text.splitlines()
    tags: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            if key == "tags":
                if value.startswith("["):
                    tags = [t.strip().strip("\"'") for t in value.strip("[]").split(",") if t.strip()]
                elif value:
                    tags = [value.strip("\"'")]
                else:
                    j = i + 1
                    while j < len(lines) and lines[j].startswith(("  - ", "- ")):
                        tags.append(lines[j].strip()[2:].strip().strip("\"'"))
                        j += 1
                        i += 1
                data["tags"] = tags
            else:
                data[key] = value
        i += 1
    return data, tags


def _render_frontmatter(data: dict, order: list[str]) -> str:
    lines = []
    for key in order:
        value = data.get(key)
        if value is None:
            continue
        if key == "tags":
            lines.append("tags:")
            for t in value:
                lines.append(f"  - {t}")
        else:
            lines.append(f"{key}: {value}")
    return "---\n" + "\n".join(lines) + "\n---\n"


def enrich_note(path: Path, tax: list[dict], max_tags: int = 3,
                min_hits: int = 1) -> dict:
    """Tag one note inside (frontmatter) and outside (Finder). Returns a
    manifest record, or a skip status."""
    try:
        text = path.read_text(errors="ignore")
    except OSError as exc:
        return {"kind": "enrich", "path": str(path), "status": "error", "detail": str(exc)}

    body, fm_text = split_frontmatter(text)
    had_fm = bool(fm_text)
    data, previous_tags = _parse_frontmatter(fm_text) if fm_text else ({}, [])
    if data.get(MARKER_KEY) == "enriched":
        return {"kind": "enrich", "path": str(path), "status": "skipped",
                "detail": "already enriched"}

    derived = derive_tags(f"{path.stem}\n{body}", tax)
    if not derived:
        return {"kind": "enrich", "path": str(path), "status": "untagged"}

    merged = list(dict.fromkeys(previous_tags + derived))[:max_tags]
    tags_added = [t for t in merged if t not in previous_tags]

    # rewrite frontmatter
    if MARKER_KEY not in data:
        data[MARKER_KEY] = "enriched"
    order = [k for k in data if k not in ("tags", MARKER_KEY)]
    order = (["tags"] if "tags" in data or tags_added else []) + order + [MARKER_KEY]
    data["tags"] = merged
    new_fm = _render_frontmatter(data, order)
    new_text = (new_fm + body) if had_fm else (new_fm + "\n" + text)
    path.write_text(new_text, encoding="utf-8")

    _, finder_added = apply_tags(path, merged, max_tags=max_tags)
    return {
        "kind": "enrich", "path": str(path), "status": "applied",
        "tags_added": tags_added, "previous_tags": previous_tags,
        "finder_added": finder_added,
    }


def undo_enrich(record: dict) -> str:
    """Remove tags we added; drop our marker if we created the frontmatter."""
    path = Path(record["path"])
    try:
        text = path.read_text(errors="ignore")
    except OSError:
        return f"missing: {path.name}"
    body, fm_text = split_frontmatter(text)
    if not fm_text:
        return f"no frontmatter: {path.name}"
    data, _tags = _parse_frontmatter(fm_text)
    previous = record.get("previous_tags") or []
    if data.get(MARKER_KEY) == "enriched":
        data.pop(MARKER_KEY, None)
        if previous:
            data["tags"] = previous
        else:
            data.pop("tags", None)
    elif "tags" in data:
        data["tags"] = previous
    if data:
        new_text = _render_frontmatter(data, list(data)) + "\n" + body
    else:
        new_text = body
    path.write_text(new_text, encoding="utf-8")
    finder_added = record.get("finder_added") or []
    if finder_added and path.exists():
        from . import tags as tagmod

        current = read_tags(path)
        tagmod.restore_tags(path, [t for t in current if t not in finder_added])
    return f"reverted {path.name}"


def run_enrich(vault_root: Path, limit: int | None, writer,
               source_root: Path | None = None) -> dict:
    """Enrich notes across the vault (excluding triage/archive zones)."""
    from . import tags as tagmod

    tax = taxonomy.load()["tags"]
    max_tags = int((cfg.load().get("tags") or {}).get("max_tags_per_file", 3))
    stats: dict[str, int] = {}
    scanned = 0
    for md in sorted(vault_root.rglob("*.md")):
        rel_parent = md.parent.name.lower()
        top = md.relative_to(vault_root).parts[0].lower() if len(md.relative_to(vault_root).parts) > 1 else ""
        if top in ENRICH_EXCLUDE or rel_parent in ENRICH_EXCLUDE:
            continue
        scanned += 1
        if limit and scanned > limit:
            break
        record = enrich_note(md, tax, max_tags=max_tags)
        stats[record["status"]] = stats.get(record["status"], 0) + 1
        if record["status"] == "untagged":
            review.enqueue(md, [], detail="enrich: no tags derivable — needs a decision")
        writer.write(json.dumps(record) + "\n")
    stats["scanned"] = scanned - 1 if limit and scanned > limit else scanned
    return stats
