"""Reversible desktop operations. Only the app's own writes are eligible for undo."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from . import actions, discover, tags


def check(path, protected):
    if (
        not path.is_absolute()
        or ".." in path.parts
        or path.is_symlink()
        or discover.is_protected(path, protected)
        or any(p.is_symlink() for p in path.parents)
    ):
        raise ValueError(f"Unsafe or protected path: {path}")


def replace(path, content, expected):
    # Prepare beside the target. Never truncate a note in place.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        shutil.copy2(path, temp)
        temp.write_bytes(content)
        if path.is_symlink() or actions._sha256(path) != expected:
            raise ValueError(f"Changed since preview: {path.name}")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class Journal:
    def __init__(self):
        self.protected = actions._protected_paths()
        self.directory = actions.HOME_RUNS / (
            time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(4).hex()
        )
        self.count = 0

    def log(self, **data):
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / "manifest.jsonl").open("a") as out:
            out.write(json.dumps(dict(kind="desktop", status="applied", **data)) + "\n")
            out.flush()
            os.fsync(out.fileno())
        self.count += 1

    def parents(self, path):
        check(path, self.protected)
        if not path.parent.exists():
            self.parents(path.parent)
            path.parent.mkdir()
            self.log(op="mkdir", path=str(path.parent))

    def create(self, path, content):
        self.parents(path)
        with path.open("xb") as out:
            out.write(content)
        self.log(op="create", path=str(path), sha=actions._sha256(path))

    def edit(self, path, content, expected):
        check(path, self.protected)
        if path.stat().st_nlink != 1:
            raise ValueError("Shared file, skipped")
        self.directory.mkdir(parents=True, exist_ok=True)
        backup = self.directory / f"{self.count}.original"
        shutil.copy2(path, backup)
        if actions._sha256(backup) != expected:
            raise ValueError("File changed, scan again")
        if backup.read_bytes() == content:
            return
        replace(path, content, expected)
        self.log(
            op="edit",
            path=str(path),
            backup=backup.name,
            before=expected,
            sha=actions._sha256(path),
        )

    def move(self, src, dest, expected, labels):
        check(src, self.protected)
        check(dest, self.protected)
        if src.stat().st_nlink != 1 or actions._sha256(src) != expected:
            raise ValueError("Source changed or shared, scan again")
        if dest.exists() and actions._sha256(dest) == expected:
            raise ValueError("Identical copy already filed. Original kept.")
        for n in range(2, 1001):
            if not dest.exists():
                break
            dest = dest.with_name(f"{src.stem} ({n}){src.suffix}")
            check(dest, self.protected)
        self.parents(dest)
        # Exclusive creation. A different volume fails safely with EXDEV.
        os.link(src, dest, follow_symlinks=False)
        try:
            src.unlink()
        except OSError:
            dest.unlink()
            raise
        self.log(
            op="move",
            path=str(dest),
            src=str(src),
            sha=expected,
            tags=tags.read_tags(dest),
        )
        tags.apply_tags(dest, labels)
        return dest


def reverse(record, directory):
    path = Path(record["path"])
    protected = actions._protected_paths()
    check(path, protected)
    op = record["op"]
    if op == "mkdir":
        try:
            path.rmdir()
        except OSError:
            pass  # never remove a nonempty directory
        return
    if not path.is_file() or actions._sha256(path) != record["sha"]:
        raise ValueError(f"Kept missing or modified file: {path.name}")
    if op == "edit":
        backup = directory / record["backup"]
        check(backup, protected)
        if actions._sha256(backup) != record["before"]:
            raise ValueError("Recovery file changed")
        replace(path, backup.read_bytes(), record["sha"])
        shutil.copystat(backup, path)
    if op == "create":
        path.unlink()
    if op == "move":
        src = Path(record["src"])
        check(src, protected)
        os.link(path, src, follow_symlinks=False)
        path.unlink()
        tags.restore_tags(src, record["tags"])
