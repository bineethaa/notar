"""Resumable local Markdown indexing. No model, filing or source writes."""

import fcntl
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing

from . import catalog, config, vaults, workspace


def run(d, report):
    cache = catalog.location(d)
    if not cache.exists():
        report("Waiting for Library. Start indexing after discovery finishes.")
        return
    db = d.db
    db.execute(
        "create table if not exists full_stamp(path text primary key, modified integer)"
    )
    with closing(
        sqlite3.connect(cache.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as c:
        total = c.execute(
            "select count(*) from inventory where kind='Notes'"
        ).fetchone()[0]
        def wait_for_capacity():
            if total < 10000 or not hasattr(os, "getloadavg"):
                return
            while os.getloadavg()[0] > max(12,(os.cpu_count() or 4)*2):
                report("Link index waiting for lower system load")
                time.sleep(15)
        wait_for_capacity()
        done = {
            p: m
            for p, m in db.execute(
                "select full_stamp.path,modified from full_stamp join notes using(path)"
            )
        }
        errors = 0
        last = 0
        pending = []
        size = 0

        def flush():
            nonlocal errors, size
            if not pending:
                return
            with db:
                db.execute("begin immediate")
                for rel, version, text in pending:
                    try:
                        path = workspace.safe(d, rel)
                        current = path.stat()
                    except (OSError, ValueError):
                        errors += 1
                        continue
                    if (
                        current.st_ino,
                        current.st_mtime_ns,
                        current.st_size,
                    ) != version:
                        errors += 1
                        continue
                    workspace.index(d, path, text)
                    db.execute(
                        "insert or replace into full_stamp values(?,?)",
                        (rel, current.st_mtime_ns),
                    )
            pending.clear()
            size = 0

        report(f"Checking {total:,} notes")
        for i, (rel, stamp) in enumerate(
            c.execute(
                "select path,modified from inventory not indexed where kind='Notes'"
            ),
            1,
        ):
            if i % 500 == 1: wait_for_capacity()
            if i % 500 == 1 and shutil.disk_usage(cache.parent).free < 2 * 1024**3:
                report("Paused · less than 2 GB free")
                return
            try:
                p = workspace.safe(d, rel)
                stat = p.stat()
                if stat.st_size > 8 * 1024**2 or not p.is_file():
                    errors += 1
                elif done.get(rel) != stat.st_mtime_ns:
                    text = p.read_text(encoding="utf-8")
                    if "\0" in text:
                        raise ValueError
                    pending.append(
                        (rel, (stat.st_ino, stat.st_mtime_ns, stat.st_size), text)
                    )
                    size += stat.st_size
            except (OSError, ValueError):
                errors += 1
            if len(pending) >= 32 or size >= 512 * 1024:
                flush()
            if time.monotonic() - last > 1:
                flush()
                last = time.monotonic()
                report(
                    f"{i / total:.1%} · {i:,} / {total:,} checked · {errors:,} skipped"
                )
        flush()
        report(f"Finished · {total - errors:,} indexed · {errors:,} skipped")


if __name__ == "__main__":
    from .desktop import Desk

    os.umask(0o077)
    vaults.bind({"op": "catalog", "vaultID": sys.argv[1]})
    with (config.config_dir() / "full.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(Desk(), lambda msg: print(msg, flush=True))
