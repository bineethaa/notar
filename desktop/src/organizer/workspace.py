"""Markdown workspace, scoped search and local link neighborhoods."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from . import discover, omnigraph
from .journal import check

WIKI = re.compile(r"(?<!!)\[\[([^\]|#\n]+)(?=[#|\]])")
SCHEMA = """
create table if not exists media_edges(source text,target text,primary key(source,target));
create table if not exists full_stamp(path text primary key, modified integer);
create table if not exists notes(id integer primary key, path text unique, stem text, tags text);
create index if not exists by_stem on notes(stem);
create virtual table if not exists search_notes using fts5(title,body);
create table if not exists edges(source text, target text, primary key(source,target));
create index if not exists incoming on edges(target);
create table if not exists node_type(path text primary key,kind text);
create table if not exists aliases(alias text,path text,primary key(alias,path));
create index if not exists aliases_by_path on aliases(path);
create index if not exists notes_lower on notes(lower(path));
create table if not exists drafts(id integer primary key, path text, body text);
"""


def safe(d, relative, folder=False):
    p = Path(relative)
    if p.is_absolute() or any(
        x.startswith(".")
        or x in discover.JUNK_DIRS
        or x.endswith(discover.BUNDLE_SUFFIXES)
        for x in p.parts
    ):
        raise ValueError("Choose a visible path inside the vault")
    if not folder and p.suffix.lower() not in (".md", ".markdown"):
        raise ValueError("Use a Markdown filename")
    root = d.vault / p
    check(root, d.protected)
    if not d.vault.is_dir():
        raise ValueError("Vault unavailable")
    return root


def allowed(d, relative, scope=""):
    try:
        path = safe(d, relative)
        return path.is_relative_to(safe(d, scope, True)) and path.is_file()
    except (OSError, ValueError):
        return False


def tags(text):
    found = set(re.findall(r"(?<![\w/])#([\w/-]+)", text))
    if text.startswith("---"):
        block = text.split("---", 2)[1]
        match = re.search(r"(?m)^tags:[ \t]*(.*(?:\n[ \t]+- .*)*)", block)
        if match:
            found.update(re.findall(r"[\w][\w/-]*", match[1]))
    return sorted(found)[:60]


def index(d, path, text):
    rel = str(path.relative_to(d.vault))
    db = d.db
    doc = omnigraph.parse(rel, text)
    db.execute("delete from media_edges where source=?", (rel,))
    db.executemany(
        "insert or ignore into media_edges values(?,?)",
        ((rel, key) for key in omnigraph.embeds(rel, text)),
    )
    db.execute("insert or replace into node_type values(?,?)", (rel, doc["kind"]))
    db.execute("delete from aliases where path=?", (rel,))
    db.executemany(
        "insert or ignore into aliases values(?,?)",
        ((key.casefold(), rel) for key in doc["aliases"]),
    )
    db.execute(
        """insert into notes(path,stem,tags) values (?,?,?) on conflict(path)
        do update set tags=excluded.tags""",
        (rel, path.stem.casefold(), json.dumps(doc["tags"])),
    )
    note_id = db.execute("select id from notes where path=?", (rel,)).fetchone()[0]
    db.execute("delete from search_notes where rowid=?", (note_id,))
    db.execute(
        "insert into search_notes(rowid,title,body) values (?,?,?)",
        (note_id, rel, text),
    )
    db.execute("delete from edges where source=?", (rel,))
    db.executemany(
        "insert or ignore into edges values(?,?)",
        ((rel, key.strip().removesuffix(".md").casefold()) for key in doc["links"]),
    )


def prune(d):
    db = d.db
    db.execute(
        "create temp table stale as select id,path from notes where path not in (select path from full_stamp) and path not like '01 Inbox/%' and ?||path not in (select path from files where scope='vault')",
        (str(d.vault) + "/",),
    )
    db.execute("delete from search_notes where rowid in (select id from stale)")
    db.execute("delete from edges where source in (select path from stale)")
    db.execute("delete from media_edges where source in (select path from stale)")
    db.execute("delete from notes where id in (select id from stale)")
    db.execute("delete from aliases where path in (select path from stale)")
    db.execute("delete from node_type where path in (select path from stale)")
    db.execute("drop table stale")


def search(d, query, scope=""):
    if query.startswith("#"):
        rows = d.db.execute(
            """select distinct notes.path from notes, json_each(notes.tags) as tag
            where tag.value=? collate nocase order by notes.path""",
            (query[1:].strip(),),
        )
        results = []
        for (path,) in rows:
            if allowed(d, path, scope):
                results.append(path)
                if len(results) == 60:
                    break
        return results
    words = re.findall(r"\w+", query)[:12]
    if not words:
        return []
    expr = " AND ".join('"' + word + '"*' for word in words)
    prefix = scope.strip("/") + "/" if scope else ""
    rows = d.db.execute(
        """select path from search_notes join notes on notes.id=search_notes.rowid
        where search_notes match ? and substr(path,1,?)=? order by bm25(search_notes,8,1) limit 100""",
        (expr, len(prefix), prefix),
    )
    return [r[0] for r in rows if allowed(d, r[0], scope)][:60]


def browse(d, req):
    rel = req.get("folder", "")
    folder = safe(d, rel, True)
    offset = max(0, int(req.get("offset", 0)))
    folders, notes = [], []
    with os.scandir(folder) as entries:
        for f in entries:
            if f.name.startswith(".") or f.is_symlink():
                continue
            sub = f.is_dir(follow_symlinks=False)
            if not sub and not f.name.lower().endswith((".md", ".markdown")):
                continue
            if sub and (
                f.name in discover.JUNK_DIRS
                or f.name.endswith(discover.BUNDLE_SUFFIXES)
            ):
                continue
            if any(
                f.path.casefold() == zone or f.path.casefold().startswith(zone + "/")
                for zone in d.protected
            ):
                continue
            (folders if sub else notes).append(f.name)

    def describe(name, directory):
        item = {"name": name, "dir": directory}
        try:
            path = folder / name
            check(path, d.protected)
            if directory:
                with os.scandir(path) as children:
                    item["count"] = sum(
                        1
                        for c in children
                        if not c.name.startswith(".")
                        and not c.is_symlink()
                        and (
                            c.is_dir(follow_symlinks=False)
                            or c.name.lower().endswith((".md", ".markdown"))
                        )
                        and not discover.is_protected(Path(c.path), d.protected)
                    )
            elif path.is_file():
                with path.open("rb") as stream:
                    item["snippet"] = " ".join(
                        stream.read(512).decode(errors="replace").split()
                    )[:110]
        except (OSError, ValueError):
            pass
        return item

    names = sorted(folders, key=str.casefold) + sorted(notes, key=str.casefold)
    return {
        "folder": rel,
        "total": len(names),
        "offset": offset,
        "items": [
            describe(name, i < len(folders))
            for i, name in enumerate(names[offset : offset + 100], offset)
        ],
    }


def resolve(d, key):
    key = key.strip().removesuffix(".md")
    direct = key + ".md"
    if allowed(d, direct):
        return direct
    exact = d.db.execute(
        "select path from notes where lower(path)=? limit 2", (direct.lower(),)
    ).fetchall()
    if len(exact) == 1 and allowed(d, exact[0][0]):
        return exact[0][0]
    results = [
        r[0]
        for r in d.db.execute(
            "select path from notes where stem=? limit 30", (Path(key).name.casefold(),)
        )
        if ("/" not in key or r[0].casefold().endswith("/" + direct.casefold()))
        and allowed(d, r[0])
    ]
    if not results:
        results = [
            r[0]
            for r in d.db.execute(
                "select path from aliases where alias=? limit 2", (key.casefold(),)
            )
            if allowed(d, r[0])
        ]
    return results[0] if len(results) == 1 else None


def backlinks(d, rel, scope=""):
    keys = [Path(rel).stem.casefold(), str(Path(rel).with_suffix("")).casefold()]
    keys.extend(
        r[0] for r in d.db.execute("select alias from aliases where path=?", (rel,))
    )
    result = set()
    for key in set(keys):
        if resolve(d, key) != rel:
            continue
        result.update(
            r[0]
            for r in d.db.execute(
                "select source from edges where target=? limit 80", (key,)
            )
            if allowed(d, r[0], scope)
        )
    return sorted(result)[:40]


def read(d, relative, scope=""):
    path = safe(d, relative)
    if not path.is_relative_to(safe(d, scope, True)):
        raise ValueError("Outside shared folder")
    if path.stat().st_size > 4_000_000:
        raise ValueError("Open notes over 4 MB in an external editor")
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    rel = str(path.relative_to(d.vault))
    links = []
    doc = omnigraph.parse(rel, text)
    for key in doc["links"][:45]:
        target = resolve(d, key)
        if not scope or target and allowed(d, target, scope):
            links.append({"key": key, "path": target})
    back = backlinks(d, rel, scope)
    return {
        "path": rel,
        "text": text,
        "sha": hashlib.sha256(raw).hexdigest(),
        "tags": doc["tags"],
        "headings": doc["headings"],
        "aliases": doc["aliases"],
        "kind": doc["kind"],
        "links": links,
        "back": sorted(set(back))[:40],
    }


def save(d, req):
    path = safe(d, req["path"])
    raw = req["text"].encode()
    if len(raw) > 4_000_000:
        raise ValueError("Editor limit is 4 MB")
    if req.get("sha"):
        d.j.edit(path, raw, req["sha"])
    else:
        d.j.create(path, raw)
    index(d, path, req["text"])
    return read(d, req["path"])


def handle(d, req):
    op = req["op"]
    if op == "browse":
        d.extra["listing"] = browse(d, req)
    elif op == "search":
        d.extra["matches"] = search(d, req["query"])
    elif op == "read":
        d.extra["note"] = read(d, req["path"])
        index(d, safe(d, req["path"]), d.extra["note"]["text"])
    elif op == "save":
        d.extra["note"] = save(d, req)
        return "Saved to the vault"
    elif op == "share":
        folder = req["folder"].strip()
        if folder:
            p = safe(d, folder, True)
            if p == d.vault or not p.is_dir():
                raise ValueError("Choose an existing vault subfolder")
            folder = str(p.relative_to(d.vault))
        d.save("shared", folder)
        return "Agent access updated"
    elif op in ("accept", "reject"):
        row = d.db.execute("select * from drafts where id=?", (req["id"],)).fetchone()
        if not row:
            raise ValueError("Proposal no longer available")
        if op == "accept":
            if not d.pref("shared") or not safe(d, row["path"]).is_relative_to(
                safe(d, d.pref("shared"), True)
            ):
                raise ValueError("Agent access changed")
            save(d, {"path": row["path"], "text": row["body"]})
        d.db.execute("delete from drafts where id=?", (req["id"],))
        return "Proposal handled"
    return ""
