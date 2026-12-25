"""Plans, manifests, apply, undo, and the single-writer run lock.

Every run writes ~/.organizer/runs/<run-id>/manifest.jsonl with one
record per executed action, so `undo` can reverse moves and tag
changes exactly. Plans live in ~/.organizer/plans/ and are plain JSON.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import discover, tags as tagmod

HOME_RUNS = Path.home() / ".organizer" / "runs"
HOME_PLANS = Path.home() / ".organizer" / "plans"
LOCK_PATH = HOME_RUNS / "lock"


@dataclass
class PlanAction:
    kind: str  # "move" | "split"
    src: str
    dest: str
    category: str
    tags: list[str] = field(default_factory=list)
    why: list[str] = field(default_factory=list)
    confidence: float = 0.0
    status: str = "planned"  # planned | review | no-rule | blocked-protected
    detail: str = ""
    segments: list[dict] = field(default_factory=list)  # for kind="split"
    delete_src: bool = False


@dataclass
class Plan:
    created: str
    source: str
    actions: list[PlanAction] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)

    @staticmethod
    def from_json(text: str) -> "Plan":
        data = json.loads(text)
        actions = [PlanAction(**a) for a in data["actions"]]
        return Plan(data["created"], data["source"], actions)


def save_plan(plan: Plan) -> Path:
    HOME_PLANS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe_source = plan.source.replace("/", "_").replace(" ", "_")
    path = HOME_PLANS / f"{stamp}-{safe_source}.json"
    path.write_text(plan.to_json(), encoding="utf-8")
    return path


def latest_plan() -> Path | None:
    plans = sorted(HOME_PLANS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return plans[0] if plans else None


# --- run lock ----------------------------------------------------------------


def acquire_lock() -> None:
    HOME_RUNS.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        try:
            pid = int(LOCK_PATH.read_text().strip() or "0")
            os.kill(pid, 0)  # raises if dead
        except (ValueError, ProcessLookupError, PermissionError):
            LOCK_PATH.unlink(missing_ok=True)  # stale lock
            return acquire_lock()
        raise RuntimeError(
            "Another organizer run is active (pid {pid}). "
            "If that is wrong, delete ~/.organizer/runs/lock".format(pid=pid)
        )


def release_lock() -> None:
    LOCK_PATH.unlink(missing_ok=True)


# --- apply -------------------------------------------------------------------


def _sha256(path: Path) -> str:
    if path.is_dir():
        digest = hashlib.sha256()
        for child in sorted(path.rglob("*")):
            digest.update(str(child.relative_to(path)).encode())
            if child.is_file():
                try:
                    digest.update(child.read_bytes())
                except OSError:
                    pass
        return "dir:" + digest.hexdigest()
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_dest(dest: Path, incoming_hash: str) -> tuple[Path, str]:
    """Return (final_dest, note). Identical -> keep original, note skip."""
    if not dest.exists():
        return dest, ""
    if _sha256(dest) == incoming_hash:
        return dest, "identical-copy-skipped"
    stem, suffix = dest.stem, dest.suffix
    for n in range(2, 1000):
        candidate = dest.with_name(f"{stem} ({n}){suffix}")
        if not candidate.exists():
            return candidate, f"renamed (conflict with same name, different content)"
    raise RuntimeError(f"Could not find free name for {dest}")


def _protected_paths() -> list[Path]:
    """Config-declared no-touch zones, resolved. Apply-time re-check so a
    stale plan can never touch a path that became protected after planning."""
    from . import config as cfg
    from . import discover as discover_mod

    try:
        data = cfg.load()
    except FileNotFoundError:
        return []
    return discover_mod.resolve_protected(
        (data.get("protected_paths") or {}).get("paths", [])
    )


def apply(plan: Plan, max_tags: int = 3) -> Path:
    """Execute 'planned' move actions; write a manifest for undo."""
    from . import discover as discover_mod
    from . import links as linksmod

    acquire_lock()
    protected = _protected_paths()
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(2).hex()
    run_dir = HOME_RUNS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = run_dir / "manifest.jsonl"
    try:
        with open(manifest, "a", encoding="utf-8") as mf:
            for action in plan.actions:
                if action.kind == "split" and action.status == "planned":
                    _apply_split(action, run_dir, mf, max_tags)
                    continue
                if action.kind != "move" or action.status != "planned":
                    continue
                src = Path(action.src)
                dest = Path(action.dest)
                if discover_mod.is_protected(src, protected) or discover_mod.is_protected(
                    dest, protected
                ):
                    mf.write(json.dumps(dict(
                        kind="move", src=action.src, dest=action.dest,
                        status="skipped", detail="protected path — refused at apply time",
                    )) + "\n")
                    action.status = "blocked-protected"
                    continue
                if not src.exists():
                    record = dict(kind="move", src=action.src, dest=action.dest,
                                  status="skipped", detail="source vanished")
                    mf.write(json.dumps(record) + "\n")
                    continue
                note = ""
                final_dest, note = _unique_dest(dest, _sha256(src))
                if note == "identical-copy-skipped":
                    record = dict(kind="move", src=action.src, dest=action.dest,
                                  status="skipped-identical", detail=note)
                    mf.write(json.dumps(record) + "\n")
                    action.status = "skipped-identical"
                    continue
                final_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(final_dest))
                tags_before, tags_added = tagmod.apply_tags(
                    final_dest, action.tags, max_tags=max_tags
                )
                action.status = "applied"
                action.dest = str(final_dest)
                record = dict(
                    kind="move", src=action.src, dest=str(final_dest),
                    category=action.category, tags_before=tags_before,
                    tags_added=tags_added, status="applied", detail=note,
                )
                mf.write(json.dumps(record) + "\n")
                if note.startswith("renamed"):
                    # conflict rename: wiki-links to the old stem now break
                    fixed = linksmod.fix_links_to(_vault_root(), src.stem, final_dest.stem)
                    for fixed_path in fixed:
                        mf.write(json.dumps(dict(
                            kind="link_fix", path=str(fixed_path), status="applied",
                            from_stem=src.stem, to_stem=final_dest.stem,
                            detail=f"[[{src.stem}]] → [[{final_dest.stem}]]",
                        )) + "\n")
                if final_dest.suffix.lower() == ".md" and str(final_dest).startswith(
                    str(_vault_root())
                ):
                    _add_related_records([final_dest], mf)
        (run_dir / "plan.json").write_text(plan.to_json(), encoding="utf-8")
    finally:
        release_lock()
    return manifest


def _vault_root() -> Path:
    from . import config as cfg

    data = cfg.load()
    return Path(str((data.get("destinations") or {}).get("vault_root", "~"))).expanduser()


_VAULT_INDEX = None


def _get_vault_index(vault_root: Path):
    """Reuse one VaultIndex per process — the vault is scanned once per run,
    not once per filed note."""
    global _VAULT_INDEX
    from . import links as linksmod

    if _VAULT_INDEX is None or _VAULT_INDEX.vault_root != vault_root:
        _VAULT_INDEX = linksmod.VaultIndex(vault_root)
    return _VAULT_INDEX


def _add_related_records(records: list[Path], mf, exclude: set[Path] | None = None) -> None:
    """Append Related sections to notes; record for undo."""
    from . import links as linksmod

    vault_root = _vault_root()
    index = _get_vault_index(vault_root)
    for note in records:
        related = index.related(note, note.read_text(errors="ignore"))
        related = [r for r in related if Path(r["path"]) not in (exclude or set())]
        linksmod.add_related(note, related)
        mf.write(json.dumps(dict(kind="related", path=str(note), status="applied")) + "\n")


def _apply_split(action: PlanAction, run_dir: Path, mf, max_tags: int) -> None:
    """Write one note per segment, then (optionally) recover-delete the original."""
    from . import links as linksmod
    from . import segment as segmod

    src = Path(action.src)
    protected = _protected_paths()
    if discover.is_protected(src, protected) or any(
        discover.is_protected(Path(seg["dest"]), protected) for seg in action.segments
    ):
        action.status = "review"
        mf.write(json.dumps(dict(
            kind="split", src=action.src, status="skipped",
            detail="protected path — refused at apply time",
        )) + "\n")
        return
    # Safety: source must still reassemble exactly as planned.
    if src.exists():
        body, _ = segmod.split_frontmatter(src.read_text(errors="ignore"))
        if not segmod.verify(body, [seg["text"] for seg in action.segments]):
            action.status = "review"
            mf.write(json.dumps(dict(
                kind="split", src=action.src, status="skipped",
                detail="source changed since plan — re-organize first",
            )) + "\n")
            return
    group = os.urandom(3).hex()
    created: list[dict] = []
    titles = [seg["filename"] for seg in action.segments]
    for seg in action.segments:
        dest = Path(seg["dest"])
        if dest.exists():
            dest = _unique_dest(dest, hashlib.sha256(seg["text"].encode()).hexdigest())[0]
        dest.parent.mkdir(parents=True, exist_ok=True)
        siblings = [
            f"[[{Path(other).stem}]]" for other in titles
            if other != seg["filename"]
        ]
        footer = (
            "\n\n---\n*Part of the same capture: " + " · ".join(siblings) + "*\n"
            if siblings else ""
        )
        frontmatter = (
            "---\n"
            f"tags: [{', '.join(seg.get('tags', []))}]\n"
            f"category: {seg['category']}\n"
            f"created: {time.strftime('%Y-%m-%d')}\n"
            f"source: \"{src.name}\"\n"
            f"split_group: {group}\n"
            "---\n\n"
        )
        dest.write_text(frontmatter + seg["text"].rstrip() + "\n" + footer, encoding="utf-8")
        tags_before, tags_added = tagmod.apply_tags(dest, seg.get("tags", []), max_tags=max_tags)
        created.append({
            "path": str(dest),
            "sha": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "tags_before": tags_before,
        })
        action.why.append(f"{seg['filename']} → {seg['category']}")
    action.status = "applied"

    mf.write(json.dumps(dict(
        kind="split", src=action.src, group=group, created=created,
        status="applied",
    )) + "\n")

    if action.delete_src and src.exists():
        deleted_dir = run_dir / "deleted"
        deleted_dir.mkdir(exist_ok=True)
        recovery = deleted_dir / src.name
        n = 2
        while recovery.exists():
            recovery = deleted_dir / f"{src.stem} ({n}){src.suffix}"
            n += 1
        shutil.move(str(src), str(recovery))
        mf.write(json.dumps(dict(
            kind="delete", src=action.src, recovery=str(recovery), status="applied",
        )) + "\n")
        # any note linking [[OldName]] now points at the first created note
        vault_root = _vault_root()
        if created:
            fixed = linksmod.fix_links_to(
                vault_root, src.stem, Path(created[0]["path"]).stem
            )
            for fixed_path in fixed:
                mf.write(json.dumps(dict(
                    kind="link_fix", path=str(fixed_path), status="applied",
                    from_stem=src.stem, to_stem=Path(created[0]["path"]).stem,
                    detail=f"[[{src.stem}]] → [[{Path(created[0]['path']).stem}]]",
                )) + "\n")

    _add_related_records([Path(c["path"]) for c in created], mf)


# --- undo --------------------------------------------------------------------


def last_manifest() -> Path | None:
    if not HOME_RUNS.exists():
        return None
    runs = sorted((d for d in HOME_RUNS.iterdir() if d.is_dir()), reverse=True)
    for run in runs:
        m = run / "manifest.jsonl"
        if m.exists() and not (run / ".undone").exists():
            return m
    return None


def find_manifest(run_id: str) -> Path | None:
    candidate = HOME_RUNS / run_id / "manifest.jsonl"
    return candidate if candidate.exists() else None


def undo(manifest_path: Path) -> list[str]:
    """Reverse the run in reverse order: restore tags, then move back."""
    from . import links as linksmod

    acquire_lock()
    report: list[str] = []
    try:
        records = [
            json.loads(line)
            for line in manifest_path.read_text().splitlines()
            if line.strip()
        ]
        if records and all(r.get("kind") == "desktop" for r in records):
            from .journal import reverse

            progress = manifest_path.with_name("undo-progress")
            done = int(progress.read_text()) if progress.exists() else 0
            for i, record in enumerate(reversed(records), 1):
                if i > done:
                    reverse(record, manifest_path.parent)
                    progress.write_text(str(i))
                    report.append(f"reversed {record['op']}")
            records = []
        for record in reversed(records):
            if record.get("status") != "applied":
                continue
            if record.get("kind") == "delete":
                recovery = Path(record["recovery"])
                src = Path(record["src"])
                if recovery.exists():
                    src.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(recovery), str(src))
                    report.append(f"restored original {src.name}")
                else:
                    report.append(f"recovery copy missing: {recovery.name}")
                continue
            if record.get("kind") == "split":
                for created in reversed(record.get("created", [])):
                    path = Path(created["path"])
                    if not path.exists():
                        continue
                    content = linksmod.remove_related_from(path.read_text(errors="ignore"))
                    if hashlib.sha256(content.encode()).hexdigest() == created["sha"]:
                        tagmod.restore_tags(path, created.get("tags_before", []))
                        path.unlink()
                        report.append(f"removed created note {path.name}")
                    else:
                        report.append(f"kept modified note: {path.name}")
                continue
            if record.get("kind") == "related":
                linksmod.undo_related(Path(record["path"]))
                continue
            if record.get("kind") == "enrich":
                from . import enrich as enrichmod

                report.append(enrichmod.undo_enrich(record))
                continue
            if record.get("kind") == "link_fix":
                linksmod.fix_links_to(
                    _vault_root(), record["to_stem"], record["from_stem"]
                )
                report.append(f"reverted links in {Path(record['path']).name}")
                continue
            if record.get("kind") != "move":
                continue
            dest = Path(record["dest"])
            if dest.exists():
                tagmod.restore_tags(dest, record.get("tags_before", []))
                src = Path(record["src"])
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), str(src))
                report.append(f"restored {src.name}")
            else:
                report.append(f"missing at destination, skipped: {dest.name}")
        manifest_path.with_name(".undone").write_text(
            time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8"
        )
    finally:
        release_lock()
    return report
