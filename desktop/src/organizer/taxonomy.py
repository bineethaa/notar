"""Adaptive tag taxonomy: controlled vocabulary that grows via review.

Seed tags ship with the package; new tags are only ever added through
`tags adopt` (human decision), never automatically. Structure:
{name, parent, description, aliases, keywords, created_by}.
"""

from __future__ import annotations

import json
from pathlib import Path

SEED_FILE = Path(__file__).parent / "data" / "seed_taxonomy.json"


def taxonomy_path() -> Path:
    from . import config as cfg

    return cfg.config_dir() / "taxonomy.json"


def load_seed() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def load() -> dict:
    path = taxonomy_path()
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"version": 1, "tags": []}


def save(tax: dict) -> Path:
    path = taxonomy_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(tax, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def seed() -> tuple[list[str], list[str]]:
    """Merge seed tags into the taxonomy. Existing entries win.
    Returns (added, skipped) name lists."""
    tax = load()
    existing = {t["name"] for t in tax["tags"]}
    added: list[str] = []
    for entry in load_seed()["tags"]:
        if entry["name"] in existing:
            continue
        tax["tags"].append({**entry, "created_by": "seed"})
        added.append(entry["name"])
    if added:
        save(tax)
    return added, [t for t in (e["name"] for e in load_seed()["tags"]) if t not in added]


def adopt(
    name: str,
    parent: str | None = None,
    description: str = "",
    aliases: list[str] | None = None,
    keywords: list[str] | None = None,
) -> dict:
    """Add a human-approved tag to the taxonomy."""
    tax = load()
    if any(t["name"].lower() == name.lower() for t in tax["tags"]):
        raise ValueError(f"Tag '{name}' already exists")
    entry = {
        "name": name,
        "parent": parent,
        "description": description,
        "aliases": aliases or [],
        "keywords": keywords or [],
        "created_by": "adopted",
    }
    tax["tags"].append(entry)
    save(tax)
    return entry


def known_terms() -> set[str]:
    """Lowercased name+aliases+keywords — used to filter suggestion noise."""
    terms: set[str] = set()
    for tag in load()["tags"]:
        for value in (tag["name"], *tag.get("aliases", []), *tag.get("keywords", [])):
            terms.add(value.lower())
            terms.update(part.lower() for part in value.replace("/", " ").split())
    return terms
