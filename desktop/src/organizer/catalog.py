"""A disposable file list, built outside the desktop command lock."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

from . import config, library, workspace
from .journal import check


def location(d):
    scope = hashlib.sha256(json.dumps(sorted(d.protected)).encode()).hexdigest()[:16]
    return config.config_dir() / f"library-{scope}.sqlite"


def build(d):
    """Publish a complete snapshot atomically, leaving the old list usable meanwhile."""
    dest = location(d)
    tmp = dest.with_suffix(".building")
    errors = []
    groups = Counter()
    with closing(sqlite3.connect(tmp)) as db:
        db.execute("pragma journal_mode=off")
        db.execute("pragma synchronous=off")
        db.execute("drop table if exists inventory")
        db.execute("drop table if exists summary")
        db.execute("create table inventory(path text, kind text, modified int)")
        db.execute("create table summary(data text)")

        def entries():
            for path, stat in library.walk(d, d.vault, errors):
                if stat is None:
                    continue
                rel = str(path.relative_to(d.vault))
                if "/" in rel:
                    groups[rel.split("/", 1)[0]] += 1
                yield rel, library.kind(path), stat.st_mtime_ns

        db.executemany("insert into inventory values(?,?,?)", entries())
        db.execute("create index by_path on inventory(path)")
        db.execute("create index by_date on inventory(modified desc)")
        db.execute("create index by_type on inventory(kind,modified desc)")
        meta = {
            "groups": groups,
            "errors": len(errors),
            "counts": dict(
                db.execute("select kind,count(*) from inventory group by kind")
            ),
        }
        db.execute("insert into summary values(?)", (json.dumps(meta),))
        db.commit()
    os.replace(tmp, dest)


def visible_children(d, folder):
    with os.scandir(folder) as children:
        for child in children:
            if child.name.startswith((".", "~$")) or child.is_symlink():
                continue
            if child.name in library.discover.JUNK_DIRS or child.name.endswith(
                library.discover.BUNDLE_SUFFIXES
            ):
                continue
            if any(
                child.path.casefold() == z or child.path.casefold().startswith(z + "/")
                for z in d.protected
            ):
                continue
            yield child


def first_page(d, folder, req):
    """An existing Markdown index makes notes accessible while enumeration runs."""
    prefix = "" if folder == d.vault else str(folder.relative_to(d.vault)) + "/"
    sqlite = d.db
    sqlite.execute("drop table if exists temp.inventory")
    sqlite.execute(
        "create temp table inventory(path text primary key,kind text,modified int)"
    )
    sqlite.execute(
        "insert into inventory select path,'Notes',id from notes where substr(path,1,?)=?",
        (len(prefix), prefix),
    )
    for child in visible_children(d, folder):
        if child.is_file(follow_symlinks=False):
            sqlite.execute(
                "insert or replace into inventory values(?,?,?)",
                (
                    prefix + child.name,
                    library.kind(Path(child.path)),
                    child.stat(follow_symlinks=False).st_mtime_ns,
                ),
            )
    return page(d, folder, req, sqlite, None)


def page(d, folder, req, db, summary):
    prefix = "" if folder == d.vault else str(folder.relative_to(d.vault)) + "/"
    selected = req.get("type", "All")
    query = req.get("filter", "").strip().casefold()
    conditions = ["1"]
    args = []
    if prefix:
        conditions.append("path>=? and path<?")
        args.extend([prefix, prefix[:-1] + "0"])
    where = " and ".join(conditions)
    if not prefix and summary:
        counts = summary["counts"]
        groups = summary["groups"]
    else:
        counts = dict(
            db.execute(
                f"select kind,count(*) from inventory where {where} group by kind", args
            )
        )
        groups = dict(
            db.execute(
                f"""select substr(rel,1,instr(rel,'/')-1),count(*) from
            (select substr(path,?) as rel from inventory where {where})
            where instr(rel,'/')>0 group by 1""",
                [len(prefix) + 1, *args],
            )
        )
    if selected != "All":
        conditions.append("kind=?")
        args.append(selected)
    total = sum(counts.values()) if selected == "All" else counts.get(selected, 0)
    if query:
        db.create_function("fold", 1, str.casefold)
        conditions.append("instr(fold(substr(path,?)),?)>0")
        args.extend([len(prefix) + 1, query])
    where = " and ".join(conditions)
    if query:
        total = db.execute(
            f"select count(*) from inventory where {where}", args
        ).fetchone()[0]
    offset = min(max(0, int(req.get("offset", 0))), max(0, (total - 1) // 100 * 100))
    items = []
    for name, kind in db.execute(
        f"select path,kind from inventory where {where} order by modified desc limit 100 offset ?",
        [*args, offset],
    ):
        try:
            path = d.vault / name
            check(path, d.protected)
            if not path.is_file():
                continue
            item = {"name": name[len(prefix) :], "type": kind, "dir": False}
            if kind == "Notes" and selected == "Notes":
                with path.open("rb") as stream:
                    item["snippet"] = " ".join(
                        stream.read(512).decode(errors="replace").split()
                    )[:110]
            items.append(item)
        except (ValueError, OSError):
            continue
    folders = sorted(
        (
            f.name
            for f in visible_children(d, folder)
            if f.is_dir(follow_symlinks=False)
        ),
        key=str.casefold,
    )
    return {
        "recursive": True,
        "folder": req.get("folder", ""),
        "offset": offset,
        "filter": query,
        "type": selected,
        "total": total,
        "items": items,
        "counts": counts,
        "unreadable": summary["errors"] if summary else 0,
        "partial": summary is None,
        "refresh": summary is None or bool(req.get("refresh")),
        "folders": [
            {
                "dir": True,
                "name": name,
                "count": groups.get(name, 0) if summary else None,
            }
            for name in folders
        ],
    }


def listing(d, req):
    folder = workspace.safe(d, req.get("folder", ""), True)
    if not folder.is_dir():
        raise ValueError("Folder unavailable. Open Library to refresh.")
    cache = location(d)
    if cache.exists():
        try:
            with closing(
                sqlite3.connect(cache.as_uri() + "?mode=ro&immutable=1", uri=True)
            ) as db:
                summary = json.loads(
                    db.execute("select data from summary").fetchone()[0]
                )
                result = page(d, folder, req, db, summary)
                if (
                    not req.get("folder")
                    and time.time() - cache.stat().st_mtime > 86400
                ):
                    result["refresh"] = True
                return result
        except (sqlite3.DatabaseError, ValueError, TypeError):
            pass
    return first_page(d, folder, req)


if __name__ == "__main__":
    import fcntl

    from . import vaults
    from .desktop import Desk

    os.umask(0o077)
    vaults.bind({"op": "catalog", "vaultID": sys.argv[1]})
    with (config.config_dir() / "catalog.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        build(Desk())
