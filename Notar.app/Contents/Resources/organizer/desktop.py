"""Local JSON bridge for the Organizer Mac app. No listening socket."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

from . import (
    actions,
    brain,
    config,
    connections,
    deep,
    discover,
    folder_sync,
    intake,
    media,
    segment,
    workspace,
)
from .brain.base import ClassItem
from .journal import Journal, check

BRAND = "04 Areas/Personal Brand"
TOPICS = {
    "Personal brand": (
        BRAND + "/07 Brand References",
        "brand/personal",
        "personal brand|personal branding|founder led|creator identity|brand positioning",
    ),
    "Storytelling": (
        BRAND + "/05 Storytelling",
        "content/storytelling",
        "storytelling|story arc|video hook|narrative structure",
    ),
    "Content strategy": (
        "08 Content Lab/Seeds",
        "content/strategy",
        "content strategy|content pillar|content calendar|short form video|creator workflow",
    ),
    "Founder": (
        "04 Areas/Founder",
        "founder/journey",
        "founder journey|startup founder|product market fit|startup fundraising",
    ),
    "Design": (
        "07 Design Lab/Ideas",
        "design/identity",
        "visual identity|typography|design system|brand identity",
    ),
    "Robotics": (
        "05 Knowledge/Engineering/Robotics",
        "tech/robotics",
        "robotics|robot arm|robotic arm|servo motor|inverse kinematics",
    ),
    "AI": (
        "05 Knowledge/Engineering/AI",
        "tech/ai",
        "language model|artificial intelligence|machine learning|neural network|ai agent",
    ),
    "ARIO": ("03 Projects/ARIO", "project/ario", "ario"),
    "ZEO": ("03 Projects/ZEO", "project/zeo", "zeo"),
}
EXTRA = {
    "instagram": "platform/instagram",
    "youtube": "platform/youtube",
    "linkedin": "platform/linkedin",
    "podcast": "source/podcast",
    "video hook": "content/hooks",
    "brand positioning": "brand/positioning",
    "personal branding": "brand/personal",
    "founder led": "founder/leadership",
    "ai agent": "tech/agents",
}
COLORS = {
    "brand": 0x9659DC,
    "tech": 0x3886DB,
    "founder": 0x32975A,
    "content": 0xEF8831,
    "design": 0xDF64A5,
    "project": 0xE85555,
    "source": 0x88909A,
    "status/idea": 0xE4B72E,
}
WIKI = re.compile(r"(?<!!)\[\[([^\]|#\n]+)(?=[#|\]])")
MD = {".md", ".markdown"}
PLAIN = MD | {
    ".txt",
    ".rst",
    ".csv",
    ".json",
    ".html",
    ".log",
    ".tex",
    ".xml",
    ".yaml",
    ".yml",
    ".srt",
    ".vtt",
}
SKIP = (".crdownload", ".download", ".part", ".tmp", ".partial", ".icloud")
SCHEMA = """
create table if not exists files(
 path text primary key, stamp text, sha text, scope text, state text, cat text,
 labels text, reason text, links text, seen int, terms text);
create table if not exists readings(path text primary key, detail text, parts text, text text);
create index if not exists hashes on files(sha);
create index if not exists queue on files(state);
create table if not exists prefs(key text primary key, value text);
create table if not exists runs(id text primary key, summary text);
create table if not exists split_runs(id text, path text);
create table if not exists examples(sha text primary key, cat text, terms text);
"""


def normalize(s):
    return re.sub(r"[_\s-]+", " ", s.casefold())


def contains(text, phrase):
    return (
        re.search(r"(?<!\w)" + re.escape(normalize(phrase)) + r"(?!\w)", text)
        is not None
    )


_LABELS = {}
for _, label, phrases in TOPICS.values():
    for phrase in phrases.split("|"):
        _LABELS.setdefault(phrase, set()).add(label)
for phrase, label in EXTRA.items():
    _LABELS.setdefault(phrase, set()).add(label)
_LABEL_PATTERN = re.compile(
    r"(?<!\w)(?=("
    + "|".join(map(re.escape, sorted(_LABELS, key=len, reverse=True)))
    + r")(?!\w))"
)


def topics(text):
    return sorted({tag for key in _LABEL_PATTERN.findall(text) for tag in _LABELS[key]})


def chunks(text, cats):
    if len(text) > 2_000_000:
        return []
    body, _ = segment.split_frontmatter(text)
    parts = segment.segment(body, cats)
    # OCR has no reliable headings. Attach unclassified lines to the
    # preceding topic, retaining every line, including introductory material.
    merged = []
    prefix = ""
    for part in parts:
        if not part.category and not merged:
            prefix += part.text
        elif merged and part.category in (None, merged[-1].category):
            merged[-1].text += part.text
        else:
            part.text = prefix + part.text
            prefix = ""
            merged.append(part)
    parts = merged
    if (
        2 <= len(parts) <= 40
        and all(p.category for p in parts)
        and len({p.category for p in parts}) > 1
        and segment.verify(body, [p.text for p in parts])
    ):
        return parts
    return []


class Desk:
    def __init__(self):
        data = config.load()
        self.vault = Path(data["destinations"]["vault_root"]).expanduser()
        self.protected = actions._protected_paths() + discover.resolve_protected(
            [str(self.vault / "09 Private"), str(self.vault / "99 Archive")]
        )
        check(self.vault, self.protected)
        self.sources = [
            (Path(s["path"]).expanduser(), s.get("recursive", True))
            for s in data.get("sources", {}).values()
        ]
        inbox = self.vault / "01 Inbox"
        if inbox not in [s for s, _ in self.sources]:
            self.sources.append((inbox, True))
        self.db = sqlite3.connect(config.config_dir() / "desktop.sqlite")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA + workspace.SCHEMA + deep.SCHEMA)
        self.extra = {}
        if self.pref("downloads", False):
            self.sources.append((Path.home() / "Downloads", False))
        self.db.execute("create table if not exists verified(path text primary key)")
        self.cats = {
            k: {
                "folder": str(self.vault / folder),
                "tags": [label],
                "match_keywords": keys.split("|"),
            }
            for k, (folder, label, keys) in TOPICS.items()
        }
        if data.get("generic_vault"):
            for key in ("ARIO", "ZEO"):
                self.cats.pop(key, None)
        self.cats["Images"] = {
            "folder": str(self.vault / "Files/Images"),
            "tags": ["image/reference"],
        }
        self.cats.update(data.get("categories", {}))
        self.cats.update(self.pref("custom", {}))
        self.model = brain.from_config(data) if self.pref("ai", False) else None
        self.provider = data.get("brain", {}).get("provider", "none")
        connection = self.pref("connection")
        if connection:
            self.provider = connection["name"]
            self.model = connections.Connection(connection) if self.pref("ai") else None
        self.signature = hashlib.sha256(
            str(
                (
                    "workspace-3",
                    self.cats,
                    data.get("brain"),
                    connection,
                    bool(self.model),
                )
            ).encode()
        ).hexdigest()[:12]
        self.j = Journal()
        self.split_auto = self.pref("split_auto", False)
        self.j.protected = self.protected

    def pref(self, key, default=None):
        row = self.db.execute("select value from prefs where key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def save(self, key, val):
        self.db.execute(
            "insert or replace into prefs values (?,?)", (key, json.dumps(val))
        )

    def classify(self, path, text, sha, terms):
        body = normalize(text)
        labels = topics(body)
        hits = []
        for name, spec in self.cats.items():
            if not spec.get("folder"):
                continue
            keys = [k for k in spec.get("match_keywords", []) if contains(body, str(k))]
            ext = any(
                path.name.lower().endswith(x.lower())
                for x in spec.get("match_extensions", [])
            )
            title = any(re.search(x, path.name) for x in spec.get("match_filename", []))
            if keys:
                hits.append((min(5, 2 + len(keys)), name, ", ".join(keys[:3])))
            elif title or (
                ext
                and not spec.get("match_filename")
                and path.suffix.lower() not in PLAIN
            ):
                hits.append(
                    (
                        3 if ext and (title or not spec.get("match_filename")) else 1,
                        name,
                        "File type or name",
                    )
                )
        hits.sort(reverse=True)
        score, cat, reason = hits[0] if hits else (0, "", "No confident match")
        ready = score >= 3 and (len(hits) < 2 or hits[1][0] < 3)
        if not ready and terms:
            best = 0
            for row in self.db.execute(
                "select * from examples order by rowid desc limit 500"
            ):
                other = set(json.loads(row["terms"]))
                common = len(other & set(terms))
                similarity = common / max(len(other | set(terms)), 1)
                if common >= 3 and similarity > max(0.3, best):
                    cat, reason, best = (
                        row["cat"],
                        "Similar to your earlier choice",
                        similarity,
                    )
            if self.model and not best:
                try:
                    key = "ai-" + self.signature + sha
                    suggestion = self.pref(key)
                    if suggestion is None:
                        result = self.model.classify(
                            ClassItem(
                                "document",
                                path.suffix,
                                brain.redact(text[:1200]),
                                {c: {"description": c} for c in self.cats},
                            )
                        )
                        suggestion = result.category if result else ""
                        if suggestion:
                            self.save(key, suggestion)
                    if suggestion in self.cats:
                        cat, reason = suggestion, "AI suggestion • check before filing"
                except Exception:  # noqa: BLE001 - provider adapters fail soft
                    reason = "AI unavailable • " + reason
        if (
            path.suffix.lower() in PLAIN | media.DOCUMENTS
            and len(hits) > 1
            and chunks(text, self.cats)
        ):
            return (
                "split",
                cat,
                labels,
                "Several topics • create separate notes and retain the original",
            )
        if len(hits) > 1 and hits[1][0] >= 3:
            reason = "Multiple matches • " + ", ".join(h[1] for h in hits[:4])
        return "ready" if ready else "review", cat, labels, reason

    def walk(self, root, recursive, library):
        check(root, self.protected)

        def failed(exc):
            self.errors.append(str(exc))

        for base, dirs, files in os.walk(root, onerror=failed):
            folder = Path(base)
            if folder != root and (
                ".git" in dirs or "pyproject.toml" in files or "package.json" in files
            ):
                dirs.clear()
                continue
            dirs[:] = [
                d
                for d in dirs
                if recursive
                and not d.startswith(".")
                and d not in discover.JUNK_DIRS
                and not d.endswith(discover.BUNDLE_SUFFIXES)
                and not (folder / d).is_symlink()
                and not discover.is_protected(folder / d, self.protected)
                and (not library or folder / d not in [s for s, _ in self.sources])
            ]
            for name in files:
                path = folder / name
                if (
                    name.startswith((".", "~$"))
                    or name.lower().endswith(SKIP)
                    or (library and path.suffix.lower() not in MD)
                    or path.is_symlink()
                    or not path.is_file()
                    or discover.is_protected(path, self.protected)
                ):
                    continue
                yield path

    def scan(self, library=False):
        if not self.vault.is_dir():
            raise ValueError("Vault unavailable")
        self.errors = []
        stamp = time.time_ns()
        scope = "vault" if library else "source"
        count = changed = 0
        self.report_time = time.monotonic()
        for root, recursive in [(self.vault, True)] if library else self.sources:
            if not root.is_dir():
                self.errors.append(f"Folder unavailable: {root}")
                continue
            for path in self.walk(root, recursive, library):
                try:
                    stat = path.stat()
                    if not library and (
                        stat.st_mtime > time.time() - 60 or not stat.st_size
                    ):
                        continue
                    count += 1
                    if count % 250 == 0 or (
                        changed
                        and count % 10 == 0
                        and time.monotonic() - self.report_time > 2
                    ):
                        self.db.commit()
                        self.report_time = time.monotonic()
                        print(
                            json.dumps(
                                {
                                    "progress": f"Checked {count:,} files · {changed:,} new or changed"
                                }
                            ),
                            flush=True,
                        )
                    sig = f"{stat.st_size}-{stat.st_mtime_ns}-{stat.st_ctime_ns}-{self.signature}"
                    if self.db.execute(
                        "update files set seen=? where path=? and stamp=? and scope=?",
                        (stamp, str(path), sig, scope),
                    ).rowcount:
                        continue
                    changed += 1
                    sha = actions._sha256(path)
                    text, visual, weak, pages = media.read(path, PLAIN)
                    if path.stat().st_ctime_ns != stat.st_ctime_ns:
                        continue
                    terms = []
                    if (
                        not library
                        and path.is_relative_to(self.vault / "01 Inbox")
                        and path.suffix.lower() in MD
                    ):
                        workspace.index(self, path, text)
                    if library:
                        workspace.index(self, path, text)
                        state, cat, labels, why = (
                            "indexed",
                            "",
                            topics(normalize(text)),
                            "",
                        )
                    else:
                        terms = [
                            k
                            for k, _ in Counter(
                                re.findall(r"[a-z]{5,}", text.lower())
                            ).most_common(40)
                        ]
                        state, cat, labels, why = self.classify(path, text, sha, terms)
                        labels.extend(
                            "image/" + re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-")
                            for x in visual[:3]
                        )
                        detail = f"{len(text.split()):,} words"
                        if path.suffix.lower() in media.MEDIA:
                            detail += f" · {pages} pages or frames"
                            if visual:
                                detail += " · " + ", ".join(visual)
                            if not cat and visual:
                                cat = "Images"
                        elif not text:
                            detail = "File type and name only"
                        if weak:
                            if state != "split":
                                state = "review"
                            why = "Check incomplete or uncertain text • " + why
                        parts = chunks(text, self.cats) if state == "split" else []
                        preview = [
                            {
                                "title": p.title[:100],
                                "category": p.category,
                                "words": len(p.text.split()),
                            }
                            for p in parts
                        ]
                        self.db.execute(
                            "insert or replace into readings values (?,?,?,?)",
                            (
                                str(path),
                                detail,
                                json.dumps(preview),
                                text if parts else "",
                            ),
                        )
                        self.db.execute(
                            "delete from verified where path=?", (str(path),)
                        )
                        if (
                            state == "split"
                            and not weak
                            and path.parent == root
                            and not root.is_relative_to(self.vault)
                        ) and all(
                            any(
                                contains(normalize(p.text), k)
                                for k in self.cats[p.category].get("match_keywords", [])
                            )
                            for p in parts
                        ):
                            why = "Verified sections • original stays in place"
                            self.db.execute(
                                "insert or replace into verified values (?)",
                                (str(path),),
                            )
                        if state == "ready" and (
                            path.parent != root
                            or root.is_relative_to(self.vault)
                            or path.stat().st_nlink != 1
                        ):
                            state, why = "review", "Inside a folder or vault • " + why
                    links = (
                        list(dict.fromkeys(WIKI.findall(text)))
                        if path.suffix.lower() in MD
                        else []
                    )
                    self.db.execute(
                        "insert or replace into files values (?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            str(path),
                            sig,
                            sha,
                            scope,
                            state,
                            cat,
                            json.dumps(sorted(set(labels))),
                            why,
                            json.dumps(links),
                            stamp,
                            json.dumps(terms),
                        ),
                    )
                except (OSError, ValueError, re.error) as exc:
                    self.errors.append(f"{path.name}: {exc}")
        self.db.execute("delete from files where scope=? and seen!=?", (scope, stamp))
        self.db.execute("""update files set state='duplicate',reason='Same bytes as another indexed file'
            where state in ('ready','review','split') and sha in
            (select sha from files group by sha having count(*)>1)""")
        self.db.execute(
            "delete from readings where path not in (select path from files where scope='source')"
        )
        if library:
            workspace.prune(self)
        self.save(
            scope,
            {
                "checked": count,
                "changed": changed,
                "errors": len(self.errors),
                "details": self.errors[:5],
                "date": time.strftime("%d %b · %H:%M"),
            },
        )
        self.db.commit()

    def file(self, row, cat, manual=False):
        src = Path(row["path"])
        check(src, self.protected)
        if not self.vault.is_dir():
            raise ValueError("Vault unavailable")
        if not any(
            src.is_relative_to(root) and (rec or src.parent == root)
            for root, rec in self.sources
        ):
            raise ValueError("Outside current sources")
        spec = self.cats[cat]
        dest = Path(spec["folder"]).expanduser() / src.name
        if not dest.is_relative_to(self.vault) or any(
            dest.is_relative_to(r) for r, _ in self.sources
        ):
            raise ValueError(
                "Destination must be inside the vault and outside watched folders"
            )
        labels = list(dict.fromkeys(spec.get("tags", []) + json.loads(row["labels"])))
        if not manual and (
            src.parent not in [r for r, _ in self.sources]
            or src.is_relative_to(self.vault)
        ):
            raise ValueError("Review nested or vault files manually")
        if manual and row["state"] == "split" and cat == row["cat"]:
            if actions._sha256(src) != row["sha"]:
                raise ValueError("Changed since scan")
            text = self.db.execute(
                "select text from readings where path=?", (str(src),)
            ).fetchone()[0]
            parts = chunks(text, self.cats)
            if not parts:
                raise ValueError("Unable to verify split")
            taken = set()
            for part in parts:
                target = self.cats[part.category]
                out = Path(target["folder"]).expanduser() / (
                    segment.slugify(part.title, taken) + ".md"
                )
                if not out.is_relative_to(self.vault) or any(
                    out.is_relative_to(r) for r, _ in self.sources
                ):
                    raise ValueError("Unsafe split destination")
                check(out, self.protected)
                labels = sorted(
                    set(target.get("tags", []) + topics(normalize(part.text)))
                )
                content = (
                    "---\nsource: "
                    + json.dumps(src.name)
                    + "\n---\n\n"
                    + part.text
                    + "\n\n"
                    + hashtags(labels)
                    + "\n"
                ).encode()
                out, note = actions._unique_dest(
                    out, hashlib.sha256(content).hexdigest()
                )
                if not note.startswith("identical"):
                    self.j.create(out, content)
                    from . import tags

                    tags.apply_tags(out, labels)
            self.db.execute("update files set state='kept' where path=?", (str(src),))
            self.db.execute(
                "insert into split_runs values (?,?)", (self.j.directory.name, str(src))
            )
            return
        out = self.j.move(src, dest, row["sha"], labels)
        self.db.execute("delete from files where path=?", (str(src),))
        self.db.execute("delete from readings where path=?", (str(src),))
        if manual:
            self.db.execute(
                "insert or replace into examples values (?,?,?)",
                (row["sha"], cat, row["terms"]),
            )
        if out.suffix.lower() in MD and out.stat().st_size <= 2_000_000:
            add_tags(self.j, out, row["sha"], labels)

    def apply_ready(self, allow_split=False):
        n = 0
        for row in self.db.execute(
            "select * from files where state='ready'"
        ).fetchall():
            try:
                self.file(row, row["cat"])
                n += 1
            except (OSError, ValueError, KeyError) as exc:
                self.db.execute(
                    "update files set state='review', reason=? where path=?",
                    (str(exc), row["path"]),
                )
        split_count = 0
        if allow_split and self.split_auto:
            for row in self.db.execute(
                "select * from files where state='split' and path in (select path from verified)"
            ).fetchall():
                try:
                    self.file(row, row["cat"], True)
                    split_count += 1
                except (OSError, ValueError, KeyError) as exc:
                    self.db.execute(
                        "update files set reason=? where path=?",
                        (str(exc), row["path"]),
                    )
        return f"Filed {n} files · split {split_count} sources"

    def snapshot(self, offset=0):
        counts = dict(
            self.db.execute("select state,count(*) from files group by state")
        )
        rows = [
            dict(r)
            for r in self.db.execute(
                """select path,state,cat,reason,labels from files
            where state not in ('indexed','kept') order by state='ready' desc, path limit 60 offset ?""",
                (offset,),
            )
        ]
        for row in rows:
            read = self.db.execute(
                "select detail,parts from readings where path=?", (row["path"],)
            ).fetchone()
            if read:
                row.update(detail=read[0], parts=json.loads(read[1]))
        runs = [
            dict(r)
            for r in self.db.execute("select * from runs order by rowid desc limit 12")
            if (actions.HOME_RUNS / r["id"] / "manifest.jsonl").is_file()
            and not (actions.HOME_RUNS / r["id"] / ".undone").exists()
        ]
        return {
            "counts": counts,
            "downloads": self.pref("downloads", False),
            "auto_file": self.pref("auto_file", False),
            "rows": rows,
            "offset": offset,
            "runs": runs,
            "cats": list(self.cats),
            "folders": {k: v.get("folder", "") for k, v in self.cats.items()},
            "sources": [str(p) for p, _ in self.sources],
            "vault": str(self.vault),
            "last": self.pref("source"),
            "index": self.pref("vault"),
            "indexedNotes": self.db.execute("select count(*) from notes").fetchone()[0],
            "provider": self.provider,
            "connection": self.pref("connection"),
            "profiles": self.pref("profiles", {}),
            "presets": connections.PRESETS,
            "codex": bool(connections.codex_path()),
            "shared": self.pref("shared", ""),
            "drafts": [
                dict(r)
                for r in self.db.execute("select * from drafts order by id limit 10")
            ],
            "pair": self.pref("pair"),
            "sync_daily": self.pref("sync_daily", False),
            "sync_last": self.pref("sync_last", ""),
            "server": str(Path(__file__).resolve().parents[1] / "organizer-mcp"),
            **self.extra,
            "ai": self.pref("ai", False),
            "daily": self.pref("daily", False),
            "split_auto": self.split_auto,
            "due": self.pref("next", 0),
            "graph": self.pref("graph", {}),
        }


def hashtags(labels):
    return " ".join(
        "#" + t for t in labels if re.fullmatch(r"[\w/-]+", t) and not t.isdigit()
    )


def add_tags(j, path, sha, labels):
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeError:
        return
    if "\x00" in text or text.count("```") % 2:
        return
    line = hashtags([t for t in labels if "#" + t not in text])
    if line:
        j.edit(path, (text + "\n\n" + line + "\n").encode(), sha)


def audit(d):
    # Exact relative paths win. Suggest replacements only for unique basenames.
    db = d.db
    db.executescript("""drop table if exists repairs;
        create table repairs(path text, old text, new text, sha text);
        create index repair_path on repairs(path);""")
    names = {}
    paths = set()
    for (value,) in db.execute("select path from files where scope='vault'"):
        key = value[len(str(d.vault)) + 1 :].rsplit(".", 1)[0]
        paths.add(key.casefold())
        stem = key.split("/")[-1].casefold()
        names[stem] = key if stem not in names else None
    missing = total = 0
    for path, raw, sha in db.execute(
        "select path,links,sha from files where scope='vault' and links!='[]'"
    ):
        for old in json.loads(raw):
            link = old.removesuffix(".md").casefold()
            if link in paths or ("/" not in link and link in names):
                continue
            if "." in link.split("/")[-1] and not old.endswith(".md"):
                continue
            target = names.get(link.split("/")[-1])
            if (
                target
                and "/" in link
                and not link.startswith(".")
                and not target.casefold().endswith("/" + link)
            ):
                db.execute(
                    "insert into repairs values(?,?,?,?)", (path, old, target, sha)
                )
                total += 1
            elif not target:
                missing += 1
    samples = [dict(r) for r in db.execute("select * from repairs limit 30")]
    brand = [
        r[0]
        for r in db.execute("""select path from files where scope='vault'
        and labels like '%brand/personal%' order by path limit 40""")
    ]
    dupes = [
        dict(r)
        for r in db.execute("""select min(path) as path,max(path) as other,count(*) as copies
        from files group by sha having count(*)>1 order by copies desc limit 25""")
    ]
    d.save(
        "graph",
        {
            "missing": missing,
            "total": total,
            "samples": samples,
            "brand": brand,
            "dupes": dupes,
        },
    )


def repair(d, req):
    match = d.db.execute(
        "select * from repairs where path=? and old=?", (req["path"], req["old"])
    ).fetchone()
    if not match:
        raise ValueError("Index the vault again")
    path = Path(match["path"])
    target = d.vault / (match["new"] + ".md")
    for p in (path, target):
        check(p, d.protected)
    check(d.vault / (match["old"] + ".md"), d.protected)
    if not target.is_file() or (d.vault / (match["old"] + ".md")).exists():
        raise ValueError("Target changed, index again")
    text = path.read_bytes().decode()
    if actions._sha256(path) != match["sha"]:
        raise ValueError("Note changed, index again")
    updated = WIKI.sub(
        lambda m: "[[" + match["new"] if m[1] == match["old"] else m[0], text
    )
    d.j.edit(path, updated.encode(), match["sha"])
    d.db.execute(
        "update files set links=?,sha=?,stamp='' where path=?",
        (json.dumps(WIKI.findall(updated)), actions._sha256(path), str(path)),
    )
    audit(d)


def dashboard(d):
    base = d.vault / BRAND
    sections = {
        "01 Identity": "Who do I help? What am I building, and why should they follow along?",
        "02 Content Pillars": "Which lessons from AI, robotics, design or building ARIO can I demonstrate?",
        "03 Platform Strategy": "What format fits each audience on YouTube, Instagram and LinkedIn?",
        "04 Visual Identity": "Which colors, type and recurring shots make the work recognizable?",
        "05 Storytelling": "Start with a problem, show the attempt, then explain what changed.",
        "06 Growth Experiments": "What did I try? What happened? What will I change next?",
        "07 Brand References": "Which ideas are worth testing in my own work?",
    }
    home = base / "00 Personal Brand Home.md"
    lines = ["# Personal Brand", "#brand/personal", "## My strategy"]
    for name, prompt in sections.items():
        path = base / name / (name[3:] + ".md")
        check(path, d.protected)
        if not path.exists():
            d.j.create(path, f"# {name[3:]}\n\n{prompt}\n\n#brand/personal\n".encode())
        lines.append(f"- [[{BRAND}/{name}/{path.stem}|{path.stem}]]")
    lines.append("\n## From the vault")
    for path in d.pref("graph", {}).get("brand", []):
        p = Path(path)
        check(p, d.protected)
        if (
            not p.is_relative_to(base)
            and p.exists()
            and not re.search(r"[\[\]|#\n]", path)
        ):
            lines.append(f"- [[{p.relative_to(d.vault).with_suffix('')}|{p.stem}]]")
    check(home, d.protected)
    marker = "<!-- Organizer brand links -->"
    end = "<!-- End Organizer brand links -->"
    block = marker + "\n" + "\n".join(lines) + "\n" + end
    if home.exists():
        sha = actions._sha256(home)
        text = home.read_bytes().decode()
        if marker not in text or end not in text:
            raise ValueError(
                "An existing personal brand home is already here. Kept it unchanged."
            )
        new = text.split(marker, 1)[0] + block + text.split(end, 1)[1]
        d.j.edit(home, new.encode(), sha)
    else:
        d.j.create(home, (block + "\n").encode())


def colors(d):
    path = d.vault / ".obsidian/graph.json"
    check(path, d.protected)
    sha = actions._sha256(path) if path.exists() else ""
    data = json.loads(path.read_text()) if sha else {}
    groups = data.setdefault("colorGroups", [])
    for tag, rgb in COLORS.items():
        query = "tag:#" + tag
        if not any(g.get("query") == query for g in groups):
            groups.append({"query": query, "color": {"a": 1, "rgb": rgb}})
    data["showTags"] = True
    content = (json.dumps(data, indent=2) + "\n").encode()
    if sha:
        d.j.edit(path, content, sha)
    else:
        d.j.create(path, content)


def perform(d, req):
    if req["op"] == "inspect_file":
        return deep.inspect_file(d, req)
    if req["op"] in {
        "deep_scan",
        "deep_queue",
        "deep_keep",
        "deep_apply",
        "deep_daily",
        "deep_auto",
    }:
        return deep.handle(d, req)
    if req["op"] == "library":
        if req.get("background"):
            from .catalog import listing
        else:
            from .library import listing

        d.extra["listing"] = listing(d, req)
        return ""
    if req["op"] == "suggest_links":
        from .atlas import suggest_links

        return suggest_links(d, req)
    if req["op"] == "tree":
        from .catalog import visible_children

        rel = req.get("path", "")
        folder = workspace.safe(d, rel, True)
        dirs, files = [], []
        for item in visible_children(d, folder):
            if item.is_dir(follow_symlinks=False):
                dirs.append(item.name)
            elif Path(item.name).suffix.lower() in MD and item.is_file(
                follow_symlinks=False
            ):
                files.append(item.name)
        d.extra["tree"] = {
            "path": rel,
            "dirs": sorted(dirs, key=str.casefold)[:150],
            "files": sorted(files, key=str.casefold)[:100],
            "more": len(files) > 100 or len(dirs) > 150,
        }
        return ""
    if req["op"] == "tags":
        d.extra["tags"] = [
            {"name": name, "count": count}
            for name, count in d.db.execute(
                """select tag.value, count(*) from notes, json_each(notes.tags) as tag
                group by tag.value collate nocase order by count(*) desc, tag.value"""
            )
        ]
        return ""
    if req["op"] == "downloads":
        d.save("downloads", bool(req["on"]))
        return "Scan folders updated"
    op = req["op"]
    if op in (
        "home",
        "day",
        "capture",
        "network",
        "voices",
        "import_voices",
        "auto_file",
        "sweep",
    ):
        return intake.handle(d, req)
    if op in ("provider", "disconnect", "test", "ask"):
        return connections.handle(d, req)
    if op in ("browse", "search", "read", "save", "share", "accept", "reject"):
        return workspace.handle(d, req)
    if op in ("preview_sync", "sync"):
        return folder_sync.run(d, req)
    if op in ("daily", "ai", "split_auto", "sync_daily"):
        d.save(op, bool(req["on"]))
        if op == "daily":
            d.save("next", 0)
        return ""
    if op == "scan":
        d.scan()
        return "Scan finished. No source files changed."
    if op == "index":
        d.scan(True)
        audit(d)
        return "Vault index updated"
    if op == "tick" and (not d.pref("daily") or time.time() < d.pref("next", 0)):
        return ""
    if op in ("tick", "now"):
        vault_filed = 0
        filed = intake.auto_file(d) if d.pref("auto_file") else 0
        d.scan()
        if op == "tick":
            d.scan(True)
            audit(d)
            d.save("next", time.time() + 86400)
            if d.pref("deep_daily", False):
                vault_filed = deep.daily(d)
        result = d.apply_ready(allow_split=True) + (
            f" · {filed} from Auto File" if filed else ""
        )
        if vault_filed:
            result += f" · {vault_filed} vault files"
        if op == "tick" and d.pref("sync_daily") and d.pref("pair"):
            result += " · " + folder_sync.run(d, req)
        return result
    if op == "apply":
        return d.apply_ready()
    if op == "brand":
        dashboard(d)
        return "Personal Brand Home is in 04 Areas / Personal Brand"
    if op == "colors":
        colors(d)
        return "Graph groups saved. Reopen Obsidian to load them."
    if op == "repair":
        repair(d, req)
        return "Link updated"
    if op == "tag":
        row = d.db.execute(
            "select * from files where scope='vault' and path=?", (req["path"],)
        ).fetchone()
        if not row:
            raise ValueError("Index again")
        p = Path(row["path"])
        check(p, d.protected)
        add_tags(d.j, p, row["sha"], json.loads(row["labels"]))
        return "Tags checked"
    if op in ("keep", "file"):
        row = d.db.execute(
            "select * from files where scope='source' and path=?", (req["path"],)
        ).fetchone()
        if not row:
            raise ValueError("Scan again")
        if op == "keep":
            d.db.execute("update files set state='kept' where path=?", (req["path"],))
            return "Kept in place until changed"
        cat = req["cat"].strip()
        if cat not in d.cats:
            if not re.fullmatch(r"[\w][\w -]{0,49}", cat):
                raise ValueError("Choose a category or enter a short folder name")
            custom = d.pref("custom", {})
            custom[cat] = {
                "folder": str(d.vault / "Files" / cat),
                "tags": ["topic/" + cat.lower().replace(" ", "-")],
            }
            d.save("custom", custom)
            d.cats.update(custom)
        d.file(row, cat, True)
        return "Decision saved"
    return ""


def main(req):
    os.umask(0o077)
    if "vaultID" in req or req["op"] in ("vaults", "open_vault", "create_vault"):
        from .vaults import bind

        result = bind(req)
        if result is not None:
            return result
    with (config.config_dir() / "desktop.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        d = Desk()
        op = req["op"]
        message = ""
        if op == "undo":
            last = d.snapshot()["runs"]
            if not last or last[0]["id"] != req["id"]:
                raise ValueError("Refresh history first")
            actions.undo(actions.find_manifest(req["id"]))
            manifest = actions.find_manifest(req["id"])
            for line in manifest.read_text().splitlines():
                record = json.loads(line)
                path = Path(record.get("path", ""))
                if (
                    path.is_relative_to(d.vault)
                    and path.suffix.lower() in MD
                    and workspace.allowed(d, str(path.relative_to(d.vault)))
                ):
                    workspace.index(d, path, path.read_text(errors="replace"))
                elif (
                    path.is_relative_to(d.vault)
                    and path.suffix.lower() in MD
                    and not path.exists()
                ):
                    deep.forget(d, str(path.relative_to(d.vault)))
                if record.get("op") == "move":
                    src = Path(record["src"])
                    if (
                        src.is_relative_to(d.vault)
                        and src.suffix.lower() in MD
                        and workspace.allowed(d, str(src.relative_to(d.vault)))
                    ):
                        workspace.index(d, src, src.read_text(errors="replace"))
            d.db.execute(
                "delete from deep_outputs where path in (select path from deep_runs where run=?)",
                (req["id"],),
            )
            d.db.execute(
                "delete from deep_queue where path in (select path from deep_runs where run=?)",
                (req["id"],),
            )
            if d.db.execute(
                "select 1 from deep_runs where run=?", (req["id"],)
            ).fetchone():
                d.save("deep_since", 0)
            d.db.execute("delete from deep_runs where run=?", (req["id"],))
            d.db.execute("delete from runs where id=?", (req["id"],))
            d.db.execute(
                "delete from files where path in (select path from split_runs where id=?)",
                (req["id"],),
            )
            d.db.execute("delete from split_runs where id=?", (req["id"],))
            prior = d.pref("sync-run-" + req["id"])
            if prior:
                d.save("pair", prior[0])
                d.save("baseline", prior[1])
                d.save("sync_daily", False)
                d.save("sync_last", "Undone • automatic sync paused")
            d.save("graph", {})
            d.db.commit()
            message = "Undone. Scan again to refresh files."
        elif op != "status":
            actions.acquire_lock()
            try:
                if op == "notar_ui":
                    from .notar_ui import handle
                    d.extra["notarResult"] = handle(d,req["request"])
                else:
                    message = perform(d, req)
            finally:
                if d.j.count:
                    d.db.execute(
                        "insert into runs values (?,?)",
                        (d.j.directory.name, f"{op} · {d.j.count} changes"),
                    )
                d.db.commit()
                actions.release_lock()
        if "note" in d.extra:
            d.extra["note"]["inline"] = deep.inline_images(d, d.extra["note"])
        return dict(**d.snapshot(max(0, int(req.get("offset", 0)))), message=message)


if __name__ == "__main__":
    try:
        print(json.dumps(main(json.load(sys.stdin))))
    except KeyboardInterrupt:
        print(
            json.dumps(
                {
                    "error": "Scan stopped. No files were moved. Run again to finish updating the index."
                }
            )
        )
    except Exception as exc:  # noqa: BLE001 - JSON error boundary
        print(json.dumps({"error": str(exc)}))
