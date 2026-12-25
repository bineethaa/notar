"""Health check: config, paths, tooling, vocabulary, skill links."""

from __future__ import annotations

import os
import shutil
import sys
import tomllib
from pathlib import Path

from rich.table import Table

from . import config as cfg
from . import skill as skillmod
from .ui import FAIL, INFO, OK, WARN, console


def _check_rows() -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []

    if sys.version_info >= (3, 11):
        rows.append((OK, "python", sys.version.split()[0]))
    else:
        rows.append((WARN, "python", f"{sys.version.split()[0]} — 3.11+ recommended"))

    data: dict = {}
    path = cfg.config_path()
    if path.exists():
        try:
            data = tomllib.loads(path.read_text())
            rows.append((OK, "config", str(path)))
        except tomllib.TOMLDecodeError as exc:
            rows.append((FAIL, "config", f"{path}: {exc}"))
    else:
        rows.append((FAIL, "config", "missing — run `organizer config init`"))

    for name, spec in (data.get("sources") or {}).items():
        src_path = Path(str(spec.get("path", ""))).expanduser()
        state = OK if src_path.exists() else WARN
        rows.append((state, f"source:{name}", str(src_path)))

    for key in ("vault_root", "files_root"):
        dest = (data.get("destinations") or {}).get(key)
        if dest:
            dest_path = Path(str(dest)).expanduser()
            detail = str(dest_path)
            if not dest_path.exists():
                detail += "  (created on first apply)"
                rows.append((INFO, f"dest:{key}", detail))
            else:
                rows.append((OK, f"dest:{key}", detail))

    brain = data.get("brain") or {}
    provider = str(brain.get("provider", "none"))
    if provider == "none":
        rows.append((INFO, "brain", "offline mode (rules + review only) — set [brain].provider to enable AI"))
    else:
        env_name = str(brain.get("api_key_env", ""))
        if os.environ.get(env_name):
            rows.append((OK, "brain", f"provider={provider}, ${env_name} found"))
        else:
            rows.append((WARN, "brain", f"provider={provider}, but ${env_name} is not set"))

    if shutil.which("tag"):
        rows.append((OK, "finder tags", "`tag` CLI available"))
    else:
        rows.append((INFO, "finder tags", "scanning via xattr (optional speed-up: brew install tag)"))

    vocab = cfg.load_vocabulary()
    if vocab:
        total_marks = sum(vocab.values())
        rows.append((OK, "tag vocabulary", f"{len(vocab)} tags across {total_marks} file-marks"))
    else:
        rows.append((INFO, "tag vocabulary", "empty — run `organizer tags import`"))

    skill_src = skillmod.source_dir()
    if not skill_src.is_dir():
        rows.append((FAIL, "skill", f"source missing at {skill_src}"))
    else:
        linked = sum(1 for _, _, state, _ in skillmod.status() if state == "linked")
        total = len(skillmod.TARGETS)
        if linked:
            rows.append((OK, "skill links", f"{linked}/{total} agent tools linked"))
        else:
            rows.append((INFO, "skill links", f"0/{total} — run `organizer skill install --all`"))

    for protected in (data.get("protected_paths") or {}).get("paths", []):
        protected_path = Path(str(protected)).expanduser()
        suffix = "exists" if protected_path.exists() else "not present"
        rows.append((INFO, "protected", f"{protected} ({suffix})"))

    return rows


def run() -> int:
    rows = _check_rows()
    table = Table(title="organizer doctor", title_justify="left")
    table.add_column("")
    table.add_column("check", style="bold")
    table.add_column("detail")
    for state, name, detail in rows:
        table.add_row(state, name, detail)
    console.print(table)
    return 1 if any(state == FAIL for state, _, _ in rows) else 0
