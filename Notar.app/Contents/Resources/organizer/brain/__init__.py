"""Brain factory, PII redaction, and the content-hash decision cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from . import anthropic, openai_compat
from .base import Brain

# Long digit runs, IBAN-style tokens, and emails never leave the machine
REDACTIONS = [
    (re.compile(r"\d{6,}"), "••••••"),
    (re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{8,}\b"), "[IBAN]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
]


def redact(text: str) -> str:
    for pattern, replacement in REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def taxonomy_signature(taxonomy: list[dict], categories: dict) -> str:
    payload = json.dumps(
        {"t": [t["name"] for t in taxonomy], "c": sorted(categories)},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


class DecisionCache:
    """content-hash -> suggestion, invalidated when taxonomy/config changes."""

    def __init__(self):
        from .. import config as cfg

        self.path = cfg.config_dir() / "brain_cache.json"
        self._data: dict = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                self._data = {}

    def get(self, file_path: Path, signature: str) -> dict | None:
        entry = self._data.get(_file_hash(file_path))
        if entry and entry.get("sig") == signature:
            return entry.get("suggestion")
        return None

    def put(self, file_path: Path, signature: str, suggestion: dict) -> None:
        self._data[_file_hash(file_path)] = {"sig": signature, "suggestion": suggestion}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data))
        except OSError:
            pass


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def from_config(data: dict) -> Brain | None:
    """Build a brain from [brain] config. Returns None for offline mode."""
    brain_cfg = data.get("brain") or {}
    provider = str(brain_cfg.get("provider", "none")).lower()
    if provider in ("none", "", "manual"):
        return None
    model = str(brain_cfg.get("model", ""))
    key_env = str(brain_cfg.get("api_key_env", ""))
    base_url = brain_cfg.get("base_url")

    if provider == "anthropic":
        key = os.environ.get(key_env or "ANTHROPIC_API_KEY", "")
        if not key:
            return None
        return anthropic.AnthropicBrain(model=model or "claude-3-5-haiku-latest", api_key=key)

    # openai + ollama (and any OpenAI-compatible endpoint) share the adapter
    if provider in ("openai", "ollama") or base_url:
        url = base_url or openai_compat.DEFAULT_URLS.get(provider, openai_compat.DEFAULT_URLS["openai"])
        key = os.environ.get(key_env or "OPENAI_API_KEY", "") if provider != "ollama" else os.environ.get(key_env, "")
        return openai_compat.OpenAICompatBrain(
            model=model or ("llama3.1" if provider == "ollama" else "gpt-4o-mini"),
            base_url=url,
            api_key=key or None,
        )
    return None
