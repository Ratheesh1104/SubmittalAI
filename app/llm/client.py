"""LLM client protocol for dependency injection."""

from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):

    def complete(self, prompt: str, *, model: str | None = None) -> str:
        """Return the raw model response text."""
        ...
