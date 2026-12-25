"""Discover existing macOS Finder tags and build the tag vocabulary.

Strategy: Spotlight (mdfind) shortlists tagged files in one call per
folder; each hit's tag names are read from the
`com.apple.metadata:_kMDItemUserTags` xattr (binary plist). If mdfind
yields nothing (no tags, or query unsupported) we fall back to a capped
directory walk reading xattrs per file.
"""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

TAG_XATTR = "com.apple.metadata:_kMDItemUserTags"
SKIP_DIRS = {".git", ".obsidian", ".Trash", "node_modules", ".venv", "__pycache__"}
SKIP_FILES = {".DS_Store"}


def _getxattr_raw(path: Path) -> bytes | None:
    """Read the tag xattr via libc getxattr (macOS os.getxattr is absent).

    Returns None when the attribute does not exist. Raises RuntimeError
    if the libc binding is unusable, so callers can fall back.
    """
    global _LIBC
    if _LIBC is None:
        import ctypes
        import ctypes.util

        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        libc.getxattr.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_uint32,
            ctypes.c_int,
        ]
        libc.getxattr.restype = ctypes.c_ssize_t
        _LIBC = libc
    path_b = os.fsencode(str(path))
    name_b = TAG_XATTR.encode()
    size = _LIBC.getxattr(path_b, name_b, None, 0, 0, 0)
    if size == -1:
        return None  # ENOATTR / EPERM / etc.
    import ctypes

    buf = ctypes.create_string_buffer(int(size))
    got = _LIBC.getxattr(path_b, name_b, buf, size, 0, 0)
    if got == -1:
        return None
    return buf.raw[:got]


_LIBC = None


def _getxattr_subprocess(path: Path) -> bytes | None:
    """Fallback: xattr -px prints the value as hex."""
    try:
        proc = subprocess.run(
            ["xattr", "-px", TAG_XATTR, str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return bytes.fromhex("".join(proc.stdout.split()))


def read_tags(path: Path) -> list[str]:
    """Return the Finder tag names on a single file (empty list if none).

    The xattr value is a binary plist array of strings; some entries
    carry a color suffix after a newline (e.g. "Work\\n2").
    """
    try:
        raw = _getxattr_raw(path)
    except Exception:
        raw = _getxattr_subprocess(path)
    if raw is None:
        return []
    try:
        items = plistlib.loads(raw)
    except (ValueError, plistlib.InvalidFileException):
        return []
    names: list[str] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, str):
                name = item.split("\n")[0].strip()
                if name:
                    names.append(name)
    return names


def _mdfind_files(root: Path) -> list[Path] | None:
    """Fast path: Spotlight shortlist of tagged files. None = unavailable."""
    try:
        proc = subprocess.run(
            ["mdfind", "-onlyin", str(root), "kMDItemUserTags == *"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return [Path(line) for line in proc.stdout.splitlines() if line.strip()][:2000]


def _walk_files(
    root: Path, max_files: int, max_depth: int
) -> list[Path]:
    """Capped walk used when Spotlight gives us nothing."""
    found: list[Path] = []
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        if len(Path(dirpath).parts) - base_depth >= max_depth:
            dirnames[:] = []
        dirnames[:] = [
            d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
        ]
        for name in filenames:
            if name in SKIP_FILES or name.startswith("~$"):
                continue
            found.append(Path(dirpath) / name)
            if len(found) >= max_files:
                dirnames[:] = []
                break
    return found


def collect_tag_counts(
    roots: list[Path], max_files_per_root: int = 1200, max_depth: int = 4
) -> Counter[str]:
    """Aggregate Finder tag usage across the given folders."""
    counts: Counter[str] = Counter()
    if sys.platform != "darwin":
        return counts
    for root in roots:
        if not root.is_dir():
            continue
        files = _mdfind_files(root)
        if not files:  # no hits or mdfind unusable -> deterministic walk
            files = _walk_files(root, max_files_per_root, max_depth)
        for file_path in files:
            for tag in read_tags(file_path):
                counts[tag] += 1
    return counts
