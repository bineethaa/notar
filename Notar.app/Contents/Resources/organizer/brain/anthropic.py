"""Anthropic Messages API brain."""

from __future__ import annotations

from .base import Brain, ClassItem, Suggestion
from .openai_compat import parse_content

API_URL = "https://api.anthropic.com/v1/messages"
SYSTEM = (
    "You are a deterministic file-classification engine. Reply with ONLY a JSON "
    'object: {"category": "<name or null>", "confidence": 0.0-1.0, '
    '"tags": ["<Finder tag>"], "rationale": "<max 12 words>"}'
)


class AnthropicBrain(Brain):
    name = "anthropic"

    def __init__(self, model: str, api_key: str):
        self.model = model
        self.api_key = api_key

    def classify(self, item: ClassItem) -> Suggestion | None:
        import json
        import urllib.request

        cats = "\n".join(f"- {n}" for n in item.categories)
        payload = {
            "model": self.model,
            "max_tokens": 300,
            "system": SYSTEM,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        f"Categories:\n{cats}\n\n"
                        f'File: name="{item.name}" type={item.suffix}\n'
                        f"Excerpt:\n{item.excerpt[:1200]}\n\nClassify it now."
                    ),
                }
            ],
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode())
            content = data["content"][0]["text"]
            return Suggestion.from_json(parse_content(content))
        except Exception as exc:
            return Suggestion(None, 0.0, rationale=f"brain unavailable: {exc}")
