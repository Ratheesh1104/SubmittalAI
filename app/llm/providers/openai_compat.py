"""OpenAI-compatible API client (NVIDIA NIM and custom endpoints)."""

from __future__ import annotations

from openai import OpenAI

from llm.config import LLMConfig


class OpenAICompatClient:
    """Shared adapter for any OpenAI-compatible chat API."""

    def __init__(self, config: LLMConfig) -> None:
        if not config.api_key:
            raise ValueError(
                "API key required. Set NVIDIA_API_KEY or LLM_API_KEY in .env"
            )
        if not config.base_url:
            raise ValueError("LLM_BASE_URL is required for OpenAI-compatible providers.")

        self._config = config
        self._client = OpenAI(api_key=config.api_key, base_url=config.base_url)

    def complete(self, prompt: str, *, model: str | None = None) -> str:
        resolved = model or self._config.requirement_extraction_model
        response = self._client.chat.completions.create(
            model=resolved,
            messages=[{"role": "user", "content": prompt}],
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError(f"Empty response from model {resolved}")
        return content.strip()
