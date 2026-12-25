"""Writing Finder tags (setxattr/removexattr via libc, subprocess fallback)."""

from __future__ import annotations

import os
import plistlib
import subprocess
from pathlib import Path

from .finder_tags import TAG_XATTR, read_tags

_LIBC = None


def _libc():
    global _LIBC
    if _LIBC is None:
        import ctypes
        import ctypes.util

        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        for fn in ("setxattr", "removexattr"):
            attr = getattr(libc, fn)
            attr.argtypes = [
                ctypes.c_char_p,
                ctypes.c_char_p,
                ctypes.c_void_p,
                ctypes.c_size_t,
                ctypes.c_uint32,
                ctypes.c_int,
            ]
            attr.restype = ctypes.c_int
        _LIBC = libc
    return _LIBC


def _setxattr(path: Path, value: bytes) -> None:
    try:
        libc = _libc()
        encoded_path = os.fsencode(str(path))
        name = TAG_XATTR.encode()
        if libc.setxattr(encoded_path, name, value, len(value), 0, 0) != 0:
            raise OSError(ctypes.get_errno() if False else 1)
    except Exception:
        hexdata = value.hex()
        subprocess.run(
            ["xattr", "-wx", TAG_XATTR, hexdata, str(path)],
            check=False,
            capture_output=True,
        )


def _removexattr(path: Path) -> None:
    try:
        libc = _libc()
        if libc.removexattr(os.fsencode(str(path)), TAG_XATTR.encode(), 0, 0) != 0:
            return
    except Exception:
        subprocess.run(
            ["xattr", "-d", TAG_XATTR, str(path)], check=False, capture_output=True
        )


def apply_tags(path: Path, wanted: list[str], max_tags: int = 3) -> tuple[list[str], list[str]]:
    """Merge wanted tags into the file's existing Finder tags.

    Returns (tags_before, tags_added). Existing tags are always kept;
    new ones fill up to max_tags total. Writing nothing returns ([], []).
    """
    before = read_tags(path)
    wanted = [t for t in wanted if t and t not in before]
    room = max(0, max_tags - len(before))
    to_add = wanted[:room]
    if not to_add:
        return before, []
    merged = before + to_add
    _setxattr(path, plistlib.dumps(merged, fmt=plistlib.FMT_BINARY))
    return before, to_add


def restore_tags(path: Path, tags_before: list[str]) -> None:
    """Set tags back to a previous list (empty list clears the xattr)."""
    if not tags_before:
        _removexattr(path)
    else:
        _setxattr(path, plistlib.dumps(tags_before, fmt=plistlib.FMT_BINARY))
