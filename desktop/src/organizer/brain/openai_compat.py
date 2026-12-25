"""OpenAI-compatible chat brain: OpenAI, Groq, OpenRouter, Ollama, LM Studio."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from .base import Brain, ClassItem, Suggestion

DEFAULT_URLS = {
    "openai": "https://api.openai.com/v1",
    "ollama": "http://localhost:11434/v1",
}

SYSTEM = (
    "You are a deterministic file-classification engine for a personal organizer. "
    "Reply with ONLY a JSON object, no prose, no code fences: "
    '{"category": "<one of the given category names or null>", '
    '"confidence": <0.0-1.0>, "tags": ["<Finder tag>"], "rationale": "<max 12 words>"}'
)


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 45) -> dict:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


def parse_content(content: str) -> dict:
    """Robustly pull the JSON object out of a model reply."""
    text = content.strip()
    fence = re.search(r"\{.*\}", text, re.DOTALL)
    if fence:
        text = fence.group(0)
    return json.loads(text)


class OpenAICompatBrain(Brain):
    name = "openai-compat"

    def __init__(self, model: str, base_url: str, api_key: str | None):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    def _user_prompt(self, item: ClassItem) -> str:
        cats = "\n".join(
            f"- {name}: {spec.get('description', 'category ' + name)}"
            for name, spec in item.categories.items()
        )
        tax = ""
        if item.taxonomy:
            tax = "Existing Finder tags (prefer these for tags):\n" + "\n".join(
                f"- {t['name']}: {t.get('description', '')}" for t in item.taxonomy[:40]
            )
        excerpt = item.excerpt[:1200]
        return (
            f"Categories:\n{cats}\n\n{tax}\n\n"
            f'File: name="{item.name}" type={item.suffix}\n'
            f"Excerpt:\n{excerpt}\n\nClassify it now."
        )

    def classify(self, item: ClassItem) -> Suggestion | None:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": self._user_prompt(item)},
            ],
            "temperature": 0,
        }
        try:
            data = _post_json(f"{self.base_url}/chat/completions", payload, self.headers)
            content = data["choices"][0]["message"]["content"]
            return Suggestion.from_json(parse_content(content))
        except Exception as exc:  # network, auth, parse — fail soft
            return Suggestion(None, 0.0, rationale=f"brain unavailable: {exc}")
