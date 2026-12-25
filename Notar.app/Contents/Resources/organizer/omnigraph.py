"""Local adaptation of RMV-Coder/OmniGraph's MarkdownParser (MIT).
Copyright (c) 2026 RMV-Coder. See macos/vendor/OmniGraph-LICENSE.txt.
"""

from __future__ import annotations

import posixpath
import re
from collections import deque
from pathlib import Path
from urllib.parse import unquote

FRONT = re.compile(r"\A---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)")
CODE = re.compile(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$|`[^`\n]*`")
WIKI = re.compile(r"!?\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?\|?[^\]\n]*\]\]")
MD = re.compile(
    r"\[[^\]\n]*\]\((?!https?://|mailto:|#)([^)\n]+?\.md)(?:#[^)]*)?\)", re.IGNORECASE
)


def embeds(path, text):
    for match in re.finditer(
        r"!\[\[([^]|#\n]+)[^]\n]*\]\]|!\[[^]\n]*\]\(([^)\n]+)\)", CODE.sub("", text)
    ):
        raw = unquote((match[1] or match[2]).strip().strip("<>")).casefold()
        if raw.startswith(("/", "http:", "https:", "data:")) or not raw.endswith(
            (".png", ".jpeg", ".jpg", ".webp", ".gif", ".heic", ".pdf", ".tiff")
        ):
            continue
        key = (
            raw
            if match[1]
            else posixpath.normpath(
                posixpath.join(posixpath.dirname(path).casefold(), raw)
            )
        )
        if not key.startswith("../"):
            yield key


def parse(path, text):
    front = FRONT.match(text)
    body = CODE.sub("", text[front.end() :] if front else text)

    def values(key):
        if not front:
            return []
        hit = re.search(r"(?m)^" + key + r":[ \t]*(.*(?:\n[ \t]+- .*)*)", front[1])
        if not hit:
            return []
        return [
            s.strip(" \t\r\n[]'\"")
            for s in re.split(r",|\n\s*- ", hit[1])
            if s.strip(" \t\r\n[]'\"")
        ]

    tags = sorted(set(values("tags")) | set(re.findall(r"(?<![\w/])#([\w/-]+)", body)))[
        :60
    ]
    keys = {k.lower() for k in tags}
    kind = "note"
    if keys & {"index", "moc"}:
        kind = "map"
    elif keys & {"daily", "journal"} or re.fullmatch(
        r"\d{4}-\d\d-\d\d", Path(path).stem
    ):
        kind = "daily"
    elif "readme" in str(path).lower():
        kind = "readme"
    targets = [
        m[1].strip()
        for m in WIKI.finditer(body)
        if Path(m[1]).suffix.lower()
        not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf"}
    ]
    for link in MD.findall(body):
        dest = posixpath.normpath(
            posixpath.join(posixpath.dirname(str(path)), unquote(link))
        )
        if not dest.startswith(("../", "/")):
            targets.append(dest)
    return {
        "kind": kind,
        "aliases": values("aliases")[:40],
        "tags": tags,
        "links": list(dict.fromkeys(targets)),
        "headings": re.findall(r"(?m)^#{1,6}[ \t]+(.+)$", body)[:80],
    }


def graph(d, focus="", depth=2, scope="", query=""):
    """Bounded breadth first expansion of the on-disk graph."""
    from . import workspace as w

    depth = max(1, min(4, int(depth)))
    nodes = {}
    edges = set()
    queue = deque()

    def add(path, step):
        if path not in nodes and len(nodes) < 160 and w.allowed(d, path, scope):
            row = d.db.execute(
                "select kind from node_type where path=?", (path,)
            ).fetchone()
            nodes[path] = {
                "id": path,
                "name": Path(path).stem,
                "kind": row[0] if row else "note",
                "depth": step,
            }
            queue.append((path, step))
        return path in nodes

    if query:
        for path in w.search(d, query, scope)[:15]:
            add(path, 0)
    elif focus:
        add(focus, 0)
    else:
        prefix = scope + "/" if scope else ""
        for (path,) in d.db.execute(
            "select source from edges where substr(source,1,?)=? group by source order by count(*) desc limit 12",
            (len(prefix), prefix),
        ):
            add(path, 0)
        if not nodes:
            for (path,) in d.db.execute(
                "select path from notes where substr(path,1,?)=? order by id desc limit 24",
                (len(prefix), prefix),
            ):
                add(path, 0)
    while queue:
        path, step = queue.popleft()
        if step >= depth:
            continue
        row = d.db.execute("select tags from notes where path=?", (path,)).fetchone()
        if not row and step == 0:
            doc = w.read(d, path, scope)
            targets = [link["path"] for link in doc["links"]]
            tags = doc["tags"]
        else:
            import json

            tags = json.loads(row[0]) if row else []
            targets = [
                w.resolve(d, r[0])
                for r in d.db.execute(
                    "select target from edges where source=? limit 22", (path,)
                )
            ]
        for target in targets:
            if target and add(target, step + 1):
                edges.add((path, target))
        for src in w.backlinks(d, path, scope)[:20]:
            if add(src, step + 1):
                edges.add((src, path))
        for tag in tags[:5]:
            if len(nodes) < 160:
                key = "#" + tag
                nodes[key] = {"id": key, "name": key, "kind": "tag", "depth": step + 1}
                edges.add((path, key))
    return {
        "nodes": list(nodes.values()),
        "edges": [{"source": a, "target": b} for a, b in sorted(edges) if a != b],
    }
