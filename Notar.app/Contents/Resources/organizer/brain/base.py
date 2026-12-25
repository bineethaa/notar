"""Brain interface: pluggable LLM classification. Providers are config-swappable."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ClassItem:
    name: str
    suffix: str
    excerpt: str  # already redacted by caller
    categories: dict  # name -> {description-ish info, folder}
    taxonomy: list[dict] = field(default_factory=list)  # [{name, description}]


@dataclass
class Suggestion:
    category: str | None
    confidence: float
    tags: list[str] = field(default_factory=list)
    rationale: str = ""

    @staticmethod
    def from_json(data: dict) -> "Suggestion":
        try:
            category = data.get("category")
            if category in ("null", ""):
                category = None
            return Suggestion(
                category=category,
                confidence=float(data.get("confidence", 0)),
                tags=[str(t) for t in (data.get("tags") or [])][:3],
                rationale=str(data.get("rationale", ""))[:200],
            )
        except (TypeError, ValueError, AttributeError):
            return Suggestion(None, 0.0, rationale="unparseable brain response")


class Brain:
    name = "base"

    def classify(self, item: ClassItem) -> Suggestion | None:
        raise NotImplementedError

    def suggest_tags(self, stats: dict) -> list[dict]:
        """Optional: propose tags from corpus stats. Returns [{name, parent, description, aliases}]."""
        return []
