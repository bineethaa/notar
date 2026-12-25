"""Wiki-links and Related sections for vault notes.

Related sections are marked with a sentinel comment so undo removes
exactly what we added. Link fixing rewrites [[OldName]] references when
an original note is split-deleted or a move renames its target.
"""

from __future__ import annotations

import re
from pathlib import Path

SENTINEL = "<!-- organizer:related -->"
RELATED_HEADER = "## Related"
MIN_WORD = 4
MAX_SCAN = 400
MAX_RELATED = 3

_WIKILINK_RE = re.compile(r"\[\[([^\]\|#]+)(#[^\]\|]*)?(\|[^\]]*)?\]\]")
_STOP = set(
    "this that with from have have been will would could their there about which while where these those your your have more some then them they what when into just like also than only over such because being".split()
)


def _significant_words(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z'-]{%d,}" % (MIN_WORD - 1), text.lower())
    return {w for w in words if w not in _STOP}


def find_related(
    note_path: Path, note_text: str, vault_root: Path, limit: int = MAX_RELATED
) -> list[dict]:
    """Rank other vault notes by shared tags/words with this note."""
    mine = _significant_words(note_text)
    if not mine:
        return []
    candidates: list[dict] = []
    scanned = 0
    for md in sorted(vault_root.rglob("*.md")):
        if md == note_path or scanned >= MAX_SCAN:
            continue
        scanned += 1
        try:
            other_text = md.read_text(errors="ignore")[:4000]
        except OSError:
            continue
        theirs = _significant_words(other_text)
        shared = sorted(mine & theirs, key=lambda w: -len(w))
        if not shared:
            continue
        candidates.append(
            {"path": md, "score": len(shared), "shared": shared[:4]}
        )
    candidates.sort(key=lambda c: -c["score"])
    return candidates[:limit]


def related_section(related: list[dict]) -> str:
    links = [f"[[{r['path'].stem}]]" for r in related]
    return f"\n{SENTINEL}\n{RELATED_HEADER}\n\n" + " · ".join(links) + "\n"


def add_related(note_path: Path, related: list[dict]) -> bool:
    """Append our Related section (replacing a previous one if present)."""
    text = note_path.read_text(errors="ignore")
    text = remove_related_from(text)
    if not related:
        return False
    note_path.write_text(text.rstrip() + "\n" + related_section(related), encoding="utf-8")
    return True


def remove_related_from(text: str) -> str:
    if SENTINEL not in text:
        return text
    pattern = re.compile(
        re.escape(SENTINEL) + r"\n" + re.escape(RELATED_HEADER) + r"\n\n.*?\n",
        re.DOTALL,
    )
    return pattern.sub("", text).rstrip() + "\n"


def undo_related(note_path: Path) -> bool:
    """Remove our Related section (undo of a related-record)."""
    text = note_path.read_text(errors="ignore")
    cleaned = remove_related_from(text)
    if cleaned != text:
        note_path.write_text(cleaned, encoding="utf-8")
        return True
    return False


def fix_links_to(vault_root: Path, old_stem: str, new_stem: str) -> list[Path]:
    """Rewrite [[OldName…]] links across the vault after a rename/delete.
    Returns the files modified."""
    modified: list[Path] = []
    pattern = re.compile(
        r"\[\[" + re.escape(old_stem) + r"(\#[^\]\|]*)?(\|[^\]]*)?\]\]"
    )
    for md in sorted(vault_root.rglob("*.md")):
        try:
            text = md.read_text(errors="ignore")
        except OSError:
            continue
        new_text, count = pattern.subn(
            lambda m: "[[" + new_stem + (m.group(1) or "") + (m.group(2) or "") + "]]",
            text,
        )
        if count:
            md.write_text(new_text, encoding="utf-8")
            modified.append(md)
    return modified


class VaultIndex:
    """One-pass word index over the vault — makes per-note Related lookups
    O(vocab) instead of O(files × reads). Built once per process.
    Skips triage/archive zones: Related lookups only make sense against
    real knowledge notes."""

    EXCLUDED = {"junkyard", "99 archive", ".obsidian", ".trash", "01 inbox"}

    def __init__(self, vault_root: Path, max_files: int = 40000):
        self.vault_root = vault_root
        self.max_files = max_files
        self._words: dict[str, set[str]] = {}
        self._built = False

    def build(self) -> None:
        if self._built:
            return
        import json

        cache_path = self.vault_root.parent / ".organizer" / "cache" / "vault_index.json"
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache: dict = {}
        if cache_path.exists():
            try:
                cache = json.loads(cache_path.read_text())
            except (json.JSONDecodeError, OSError):
                cache = {}
        new_cache: dict = {}
        scanned = 0
        for md in sorted(self.vault_root.rglob("*.md")):
            rel = md.relative_to(self.vault_root)
            if rel.parts[0].lower() in self.EXCLUDED:
                continue
            if scanned >= self.max_files:
                break
            rel_str = str(rel)
            try:
                st = md.stat()
                key = f"{rel_str}|{int(st.st_mtime)}|{st.st_size}"
            except OSError:
                continue
            if key in cache:
                self._words[str(md)] = set(cache[key])
                new_cache[key] = cache[key]
                scanned += 1
                continue
            try:
                text = md.read_text(errors="ignore")[:4000]
            except OSError:
                continue
            words = list(_significant_words(md.stem + " " + text))
            self._words[str(md)] = set(words)
            new_cache[key] = words
            scanned += 1
        try:
            cache_path.write_text(json.dumps(new_cache))
        except OSError:
            pass
        self._built = True

    def related(self, note_path: Path, text: str, limit: int = MAX_RELATED) -> list[dict]:
        self.build()
        mine = _significant_words(text)
        if not mine:
            return []
        scored = []
        for path_str, theirs in self._words.items():
            if path_str == str(note_path):
                continue
            shared = mine & theirs
            if shared:
                scored.append((len(shared), path_str, sorted(shared, key=len, reverse=True)[:4]))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [
            {"path": Path(p), "score": score, "shared": shared}
            for score, p, shared in scored[:limit]
        ]
