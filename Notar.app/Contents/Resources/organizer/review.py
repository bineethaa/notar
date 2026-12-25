"""Review queue: unknown items wait here; decisions create categories.

Learning write-back goes to a machine-managed sidecar (learned.json) so
the human's organizer.toml is never rewritten by the tool. Pipeline
merges learned categories under config categories.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import time
from contextlib import contextmanager
from pathlib import Path

from . import config as cfg
from .extract import get_text
from .brain import redact

_LOCK_FILE = None


@contextmanager
def _exclusive():
    """Serialize queue read-modify-write across processes (parallel planning)."""
    global _LOCK_FILE
    if _LOCK_FILE is None:
        lock_path = cfg.config_dir() / ".review.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        _LOCK_FILE = open(lock_path, "w")
    fcntl.flock(_LOCK_FILE, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(_LOCK_FILE, fcntl.LOCK_UN)


def _queue_path() -> Path:
    return cfg.config_dir() / "review_pending.json"


def _learned_path() -> Path:
    return cfg.config_dir() / "learned.json"


def _load(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            pass
    return default


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def enqueue(path: Path, matches: list, detail: str = "") -> str:
    """Add an item to the pending queue (dedup by path+size+mtime)."""
    with _exclusive():
        queue = _load(_queue_path(), [])
        item_id = _item_id(path)
        if any(entry["id"] == item_id for entry in queue):
            return item_id
        excerpt = redact(get_text(path)[:600]) or f"(binary file, {path.suffix or 'no suffix'})"
        queue.append(
            {
                "id": item_id,
                "path": str(path),
                "queued_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "detail": detail,
                "rule_matches": [
                    {"category": m.category, "confidence": m.confidence, "why": m.why}
                    for m in matches[:3]
                ],
                "excerpt": excerpt,
            }
        )
        _save(_queue_path(), queue)
    return item_id


def pending() -> list[dict]:
    return _load(_queue_path(), [])


def queued_ids() -> set[str]:
    """Ids already waiting in the queue — used to skip re-planning."""
    return {entry["id"] for entry in pending()}


def item_id(path: Path) -> str:
    return _item_id(path)


def decide(
    item_id: str,
    category: str,
    new_category: bool = False,
    folder: str | None = None,
    tags: list[str] | None = None,
    keywords: list[str] | None = None,
) -> dict:
    """Record a decision: create/extend a category, drop the queue item."""
    with _exclusive():
        return _decide_locked(item_id, category, new_category, folder, tags, keywords)


def _decide_locked(
    item_id: str,
    category: str,
    new_category: bool,
    folder: str | None,
    tags: list[str] | None,
    keywords: list[str] | None,
) -> dict:
    queue = pending()
    entry = next((e for e in queue if e["id"] == item_id), None)
    if entry is None:
        raise ValueError(f"No pending item '{item_id}'")

    learned = _load(_learned_path(), {"categories": {}, "history": []})
    created = None
    if new_category:
        name = category
        folder = folder or str(Path.home() / "brain" / "Files" / name.replace("/", "_"))
        learned["categories"][name] = {
            "folder": folder,
            "tags": tags or [],
            "match_keywords": keywords or [],
            "created_from": entry["path"],
            "created_at": time.strftime("%Y-%m-%d"),
        }
        created = name
    else:
        spec = learned["categories"].setdefault(category, {"tags": [], "match_keywords": []})
        for tag in tags or []:
            if tag not in spec["tags"]:
                spec["tags"].append(tag)
        for kw in keywords or []:
            if kw.lower() not in [k.lower() for k in spec["match_keywords"]]:
                spec["match_keywords"].append(kw)

    learned["history"].append(
        {
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "path": entry["path"],
            "category": category,
            "new_category": new_category,
        }
    )
    _save(_learned_path(), learned)
    _save(_queue_path(), [e for e in queue if e["id"] != item_id])
    return {"category": category, "created": created, "path": entry["path"]}


def learned_categories() -> dict:
    return _load(_learned_path(), {}).get("categories", {})


def _item_id(path: Path) -> str:
    stat = path.stat()
    key = f"{path}|{stat.st_size}|{int(stat.st_mtime)}"
    return hashlib.sha1(key.encode()).hexdigest()[:10]
