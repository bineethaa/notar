"""Install and inspect the portable Agent Skill across agent tools.

One canonical copy (skill/organizer in the repo), symlinked into every
tool's skills folder — update once, works everywhere.
"""

from __future__ import annotations

import os
from pathlib import Path

# Verified install locations (vendor docs, Oct 2026). Codex shares the
# cross-tool `~/.agents/skills` location with several other clients.
TARGETS: dict[str, str] = {
    "agents": "~/.agents/skills",  # Codex + cross-tool location
    "claude": "~/.claude/skills",
    "cursor": "~/.cursor/skills",
    "gemini": "~/.gemini/skills",
    "copilot": "~/.copilot/skills",
    "opencode": "~/.config/opencode/skills",
}


def source_dir() -> Path:
    """Where the canonical skill folder lives."""
    override = os.environ.get("ORGANIZER_SKILL_DIR")
    if override:
        return Path(override).expanduser()
    # src/organizer/skill.py -> repo root
    return Path(__file__).resolve().parents[2] / "skill" / "organizer"


def _dest(name: str) -> Path:
    return Path(TARGETS[name]).expanduser() / "organizer"


def install(targets: list[str]) -> list[tuple[str, Path, str, str]]:
    """Symlink the canonical skill into each target. Never overwrites
    a real (non-symlink) path. Returns (target, dest, status, detail)."""
    src = source_dir()
    if not src.is_dir():
        return [
            (name, _dest(name), "error", f"skill source missing at {src}")
            for name in targets
        ]
    rows: list[tuple[str, Path, str, str]] = []
    for name in targets:
        dest = _dest(name)
        try:
            if dest.is_symlink():
                if dest.resolve() == src.resolve():
                    rows.append((name, dest, "already linked", str(src)))
                else:
                    dest.unlink()
                    dest.symlink_to(src)
                    rows.append((name, dest, "relinked", str(src)))
            elif dest.exists():
                rows.append((name, dest, "skipped", "real path exists; not overwritten"))
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.symlink_to(src)
                rows.append((name, dest, "linked", str(src)))
        except OSError as exc:
            rows.append((name, dest, "error", str(exc)))
    return rows


def status() -> list[tuple[str, Path, str, str]]:
    rows: list[tuple[str, Path, str, str]] = []
    src = source_dir()
    for name in TARGETS:
        dest = _dest(name)
        if dest.is_symlink():
            rows.append((name, dest, "linked", str(Path(os.readlink(dest)))))
        elif dest.exists():
            rows.append((name, dest, "exists", "not managed by organizer"))
        else:
            hint = "run `organizer skill install --all`" if src.is_dir() else "skill source missing"
            rows.append((name, dest, "missing", hint))
    return rows
