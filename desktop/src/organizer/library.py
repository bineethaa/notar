"""Visible files, independently of the Markdown search index."""

import os
from collections import Counter
from pathlib import Path

from . import discover, media, workspace
from .journal import check


def walk(d, folder, errors, *, analysis=False):
    """Never descend into excluded trees. Report inaccessible subfolders."""
    stack = [folder]
    while stack:
        parent = stack.pop()
        try:
            check(parent, d.protected)
            with os.scandir(parent) as entries:
                children = list(entries)
            if (
                analysis
                and parent != d.vault
                and any(
                    f.name in {".git", "pyproject.toml", "package.json"}
                    for f in children
                )
            ):
                continue
            for f in children:
                if f.name.startswith((".", "~$")) or f.is_symlink():
                    continue
                if f.name in discover.JUNK_DIRS or f.name.endswith(
                    discover.BUNDLE_SUFFIXES
                ):
                    continue
                lower = f.path.casefold()
                if any(lower == z or lower.startswith(z + "/") for z in d.protected):
                    continue
                try:
                    if f.is_dir(follow_symlinks=False):
                        stack.append(Path(f.path))
                        yield Path(f.path), None
                    elif f.is_file(follow_symlinks=False):
                        yield Path(f.path), f.stat(follow_symlinks=False)
                except OSError:
                    errors.append(f.name)
        except (OSError, ValueError):
            errors.append(parent.name)


def kind(p):
    ext = p.suffix.lower()
    if ext in {".md", ".markdown"}:
        return "Notes"
    if ext in media.IMAGES:
        return "Images"
    if ext in {".pdf", ".txt", ".docx", ".csv", ".rst", ".rtf"}:
        return "Documents"
    return "Other"


def listing(d, req):
    folder = workspace.safe(d, req.get("folder", ""), True)
    if not folder.is_dir():
        raise ValueError("Folder unavailable. Return to Library to refresh.")
    query = req.get("filter", "").strip().casefold()
    selected = req.get("type", "All")
    errors = []
    files = []
    counts = Counter()
    groups = Counter()
    for path, stat in walk(d, folder, errors):
        relative = str(path.relative_to(folder))
        top, slash, _ = relative.partition("/")
        if stat is None:
            if not slash:
                groups[top] += 0
            continue
        if slash:
            groups[top] += 1
        category = kind(path)
        counts[category] += 1
        if (selected == "All" or selected == category) and query in relative.casefold():
            files.append((stat.st_mtime_ns, relative, category))
    files.sort(key=lambda x: (-x[0], x[1].casefold()))
    offset = min(
        max(0, int(req.get("offset", 0))), max(0, (len(files) - 1) // 100 * 100)
    )
    items = []
    for _, name, category in files[offset : offset + 100]:
        item = {"name": name, "dir": False, "type": category}
        if category == "Notes":
            try:
                p = folder / name
                check(p, d.protected)
                with p.open("rb") as stream:
                    item["snippet"] = " ".join(
                        stream.read(512).decode(errors="replace").split()
                    )[:110]
            except (OSError, ValueError):
                continue
        items.append(item)
    return {
        "folder": req.get("folder", ""),
        "recursive": True,
        "filter": query,
        "type": selected,
        "counts": dict(counts),
        "unreadable": len(errors),
        "total": len(files),
        "offset": offset,
        "folders": [
            {"name": k, "dir": True, "count": groups[k]}
            for k in sorted(groups, key=str.casefold)
        ],
        "items": items,
    }
