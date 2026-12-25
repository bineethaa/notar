"""File discovery: source walks, junk filtering, atomic bundles, protection."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

JUNK_DIRS = {".git", ".obsidian", ".Trash", "node_modules", ".venv", "__pycache__"}
JUNK_FILES = {".DS_Store"}
BUNDLE_SUFFIXES = (".app", ".pkg", ".bundle", ".framework")


@dataclass
class Item:
    path: Path
    is_bundle: bool = False


def resolve_protected(protected: list[str]) -> list[str]:
    """Normalized absolute protected paths (lowercased — macOS filesystems
    are case-insensitive by default, so `~/Codebase` must equal `~/codebase`)."""
    resolved = []
    for entry in protected:
        path = Path(str(entry)).expanduser().resolve()
        resolved.append(str(path).rstrip("/").lower())
    return resolved


def is_protected(path: Path, protected: list[str]) -> bool:
    """True if path is a protected path or inside one. Case-insensitive on
    purpose: over-protecting is always the safe direction. Checks BOTH the
    literal path and its resolved target, so a symlink living inside a
    protected folder is protected even if its target lives elsewhere."""
    candidates = [str(path)]
    try:
        candidates.append(str(path.resolve()))
    except OSError:
        pass
    for candidate in candidates:
        resolved = candidate.rstrip("/").lower()
        if any(
            resolved == zone or resolved.startswith(zone + "/") for zone in protected
        ):
            return True
    return False


def discover(
    root: Path, recursive: bool = True, max_items: int = 5000
) -> list[Item]:
    """Walk a source, skipping junk; bundles (.app etc.) are atomic units."""
    if root.is_file():
        return [Item(root)]
    items: list[Item] = []
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        depth = len(here.parts) - base_depth
        bundles = [d for d in dirnames if d.endswith(BUNDLE_SUFFIXES)]
        for bundle in bundles:
            items.append(Item(here / bundle, is_bundle=True))
        dirnames[:] = [
            d
            for d in dirnames
            if d not in JUNK_DIRS
            and not d.startswith(".")
            and not d.endswith(BUNDLE_SUFFIXES)
        ]
        if not recursive and depth >= 1:
            dirnames[:] = []
        for name in filenames:
            if name in JUNK_FILES or name.startswith("~$") or name.startswith("."):
                continue
            items.append(Item(here / name))
            if len(items) >= max_items:
                return items
    return items
