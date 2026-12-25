"""Local capture, timestamp matching and repeatable Wispr Flow imports."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

from . import omnigraph, workspace
from .journal import check

DROP = "01 Inbox/Auto File"


def day_note(d, day):
    day = date.fromisoformat(day).isoformat()
    rel = f"02 Daily/{day}.md"
    p = workspace.safe(d, rel)
    if p.exists():
        return workspace.read(d, rel)
    return {
        "path": rel,
        "text": "",
        "links": [],
        "back": [],
        "sha": "",
        "tags": [],
        "kind": "daily",
        "headings": [],
    }


def event_at(events, moment):
    hits = [
        e for e in events if not e.get("allDay") and e["start"] <= moment < e["end"]
    ]
    return hits[0] if len(hits) == 1 else None


def timestamp(value):
    if isinstance(value, (float, int)):
        return datetime.fromtimestamp(
            value / 1000 if value > 1e11 else value, UTC
        ).astimezone()
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone()


def wispr(d, req):
    path = Path(req["file"])
    check(path, d.protected)
    if path.suffix.lower() != ".json" or path.stat().st_size > 100_000_000:
        raise ValueError("Choose a Wispr JSON export under 100 MB")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    if isinstance(data, dict):
        data = next(
            (
                data[k]
                for k in ("notes", "history", "data", "dictations")
                if isinstance(data.get(k), list)
            ),
            None,
        )
    if not isinstance(data, list):
        raise ValueError("Expected a list of Wispr notes or dictations")
    unique = {}
    skipped = 0
    for record in data:
        if not isinstance(record, dict):
            skipped += 1
            continue
        text = next(
            (
                record[k].strip()
                for k in (
                    "editedText",
                    "formattedText",
                    "text",
                    "asrText",
                    "transcript",
                    "content",
                    "body",
                )
                if isinstance(record.get(k), str) and record[k].strip()
            ),
            "",
        )
        try:
            moment = timestamp(
                record.get("timestamp")
                or record.get("createdAt")
                or record.get("created_at")
            )
        except (ValueError, OverflowError, OSError):
            skipped += 1
            continue
        if not text or len(text) > 1_000_000:
            skipped += 1
            continue
        key = hashlib.sha256((moment.isoformat() + text).encode()).hexdigest()[:16]
        local = moment.strftime("%Y-%m-%d %H%M")
        relative = f"01 Inbox/Voice/{local} {key}.md"
        target = workspace.safe(d, relative)
        if target.exists() or key in unique:
            skipped += 1
            continue
        event = event_at(req.get("events", []), moment.timestamp())
        unique[key] = (relative, text, moment, event)
    if req["op"] == "voices":
        d.extra["voices"] = {
            "file": str(path),
            "digest": digest,
            "count": len(unique),
            "skipped": skipped,
            "sample": [
                {
                    "date": dt.strftime("%d %b %Y · %H:%M"),
                    "text": text[:100],
                    "event": event["title"] if event else "",
                }
                for _, text, dt, event in list(unique.values())[:8]
            ],
        }
        return "Preview only. Your export is unchanged."
    if digest != req["digest"]:
        raise ValueError("The export changed. Preview it again.")
    for relative, text, moment, event in unique.values():
        title = event["title"].replace("\n", " ") if event else "Voice note"
        body = f"# {title} · {moment:%H:%M}\n\n{text}\n\n[[02 Daily/{moment:%Y-%m-%d}|{moment:%d %b %Y}]] · #source/wispr\n"
        out = workspace.safe(d, relative)
        d.j.create(out, body.encode())
        workspace.index(d, out, body)
    return f"Imported {len(unique)} voice notes · {skipped} duplicate or unsupported records skipped"


def auto_file(d):
    drop = workspace.safe(d, DROP, True)
    if not drop.is_dir():
        return 0
    count = 0
    for path in drop.iterdir():
        if (
            path.suffix.lower() != ".md"
            or path.name.startswith(".")
            or path.is_symlink()
            or not path.is_file()
        ):
            continue
        try:
            check(path, d.protected)
            st = path.stat()
            if st.st_size > 2_000_000 or st.st_mtime > datetime.now().timestamp() - 60:
                continue
            raw = path.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            text = raw.decode()
            if re.search(r"!?(?:\[\[[^\]]*/|\[[^\]]*\]\((?!https?://))", text):
                continue
            state, cat, labels, _ = d.classify(path, text, sha, [])
            if state != "ready" or not cat:
                continue
            spec = d.cats[cat]
            out = Path(spec["folder"]).expanduser() / path.name
            check(out, d.protected)
            if (
                not out.is_relative_to(d.vault)
                or out.exists()
                or any(out.is_relative_to(root) for root, _ in d.sources)
            ):
                continue
            if d.db.execute(
                "select 1 from edges where target in (?,?) limit 1",
                (
                    path.stem.casefold(),
                    str(path.relative_to(d.vault).with_suffix("")).casefold(),
                ),
            ).fetchone():
                continue
            labels = sorted(set(labels + spec.get("tags", [])))
            destination = d.j.move(path, out, sha, labels)
            from .desktop import add_tags

            add_tags(d.j, destination, sha, labels)
            workspace.index(d, destination, destination.read_text())
            d.db.execute("delete from files where path=?", (str(path),))
            count += 1
        except (ValueError, OSError, KeyError):
            continue
    return count


def handle(d, req):
    op = req["op"]
    if op == "home":
        d.extra.update(listing=workspace.browse(d, {}), note=day_note(d, req["date"]))
    elif op == "day":
        d.extra["note"] = day_note(d, req["date"])
    elif op == "network":
        if not req.get("focus") and not req.get("query"):
            from .atlas import overview
            d.extra["network"] = overview(d, req)
            return ""
        d.extra["network"] = omnigraph.graph(
            d, req.get("focus", ""), req.get("depth", 2), query=req.get("query", "")
        )
    elif op in ("voices", "import_voices"):
        return wispr(d, req)
    elif op == "auto_file":
        if req["on"]:
            d.j.parents(workspace.safe(d, DROP + "/note.md"))
        d.save("auto_file", bool(req["on"]))
    elif op == "sweep":
        return f"Filed {auto_file(d)} Markdown notes"
    elif op == "capture":
        now = datetime.now()
        text = req["text"].strip()
        if not text:
            raise ValueError("Enter a capture first")
        path = f"01 Inbox/Capture {now:%Y-%m-%d %H%M%S-%f}.md"
        event = event_at(req.get("events", []), now.timestamp())
        prefix = ("# " + event["title"].replace("\n", " ") + "\n\n") if event else ""
        d.extra["note"] = workspace.save(
            d,
            {
                "path": path,
                "text": prefix
                + text
                + f"\n\n[[02 Daily/{now:%Y-%m-%d}|{now:%d %b %Y}]] · #capture\n",
            },
        )
        return "Saved to Inbox"
    return ""
