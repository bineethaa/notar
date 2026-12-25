"""Two-way Markdown sync. Explicit folder pair, three-way hashes and no deletions."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from . import actions, discover, workspace
from .journal import check


def roots(d, pair):
    local = workspace.safe(d, pair["folder"], True)
    remote = Path(pair["peer"]).expanduser()
    check(remote, d.protected)
    if not remote.is_dir() or not local.is_dir() or local == d.vault:
        raise ValueError("Choose an existing vault subfolder and a separate folder")
    for base in [d.vault, *[p for p, _ in d.sources]]:
        if remote.is_relative_to(base) or base.is_relative_to(remote):
            raise ValueError("Sync folder cannot overlap watched folders or the vault")
    return local, remote


def inventory(d, root):
    result = {}

    def failed(exc):
        raise exc

    for base, dirs, files in os.walk(root, onerror=failed):
        here = Path(base)
        if ".git" in dirs:
            dirs.clear()
            continue
        dirs[:] = [
            n
            for n in dirs
            if not n.startswith(".")
            and n not in discover.JUNK_DIRS
            and not n.endswith(discover.BUNDLE_SUFFIXES)
            and not (here / n).is_symlink()
            and not discover.is_protected(here / n, d.protected)
        ]
        for name in files:
            if name.startswith(".") or not name.lower().endswith((".md", ".markdown")):
                continue
            path = here / name
            if (
                path.is_symlink()
                or not path.is_file()
                or discover.is_protected(path, d.protected)
            ):
                continue
            result[str(path.relative_to(root))] = actions._sha256(path)
    return result


def plan(d, pair):
    a, b = roots(d, pair)
    left, right = inventory(d, a), inventory(d, b)
    baseline = d.pref("baseline", {}) if pair == d.pref("pair") else {}
    changes = []
    for rel in sorted(left.keys() | right.keys()):
        x, y, prior = left.get(rel), right.get(rel), baseline.get(rel)
        if x == y:
            continue
        if not prior and not y or prior and y == prior and x:
            direction = "Export"
        elif not prior and not x or prior and x == prior and y:
            direction = "Import"
        else:
            direction = "Conflict"
        changes.append({"path": rel, "direction": direction, "left": x, "right": y})
    token = hashlib.sha256(
        json.dumps([pair, changes], sort_keys=True).encode()
    ).hexdigest()
    return a, b, left, right, changes, token


def run(d, req):
    auto = req["op"] == "tick"
    pair = (
        d.pref("pair")
        if auto
        else {"folder": req["folder"].strip(), "peer": req["peer"].strip()}
    )
    a, b, left, right, changes, token = plan(d, pair)
    if req["op"] == "preview_sync":
        d.extra["preview"] = {
            "changes": changes[:150],
            "total": len(changes),
            "token": token,
            "pair": pair,
            "conflicts": sum(c["direction"] == "Conflict" for c in changes),
        }
        return "Preview only. No files changed."
    if not auto and req.get("token") != token:
        raise ValueError("Files changed. Preview again before syncing.")
    baseline = {p: x for p, x in left.items() if right.get(p) == x}
    if pair == d.pref("pair"):
        baseline = {**d.pref("baseline", {}), **baseline}
    count = 0
    for c in changes:
        if c["direction"] == "Conflict":
            continue
        path = c["path"]
        src, dest, expected, old = (
            (a / path, b / path, c["left"], c["right"])
            if c["direction"] == "Export"
            else (b / path, a / path, c["right"], c["left"])
        )
        check(src, d.protected)
        check(dest, d.protected)
        if src.stat().st_size > 16_000_000:
            raise ValueError("Sync limit is 16 MB per note")
        raw = src.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Source changed. Preview again.")
        if old:
            d.j.edit(dest, raw, old)
        else:
            d.j.create(dest, raw)
        if dest.is_relative_to(d.vault):
            workspace.index(d, dest, raw.decode("utf-8", errors="replace"))
        baseline[path] = expected
        count += 1
    if d.j.count:
        d.save(
            "sync-run-" + d.j.directory.name, [d.pref("pair"), d.pref("baseline", {})]
        )
    if pair != d.pref("pair"):
        d.save("sync_daily", False)
    d.save("pair", pair)
    d.save("baseline", baseline)
    info = f"{count} synced · {len(changes) - count} conflicts skipped"
    d.save("sync_last", time.strftime("%d %b %H:%M") + " · " + info)
    return info
