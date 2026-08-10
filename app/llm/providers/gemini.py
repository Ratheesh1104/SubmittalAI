"""Google Gemini API client."""

from __future__ import annotations

import google.generativeai as genai

from llm.config import LLMConfig


class GeminiClient:

    def __init__(self, config: LLMConfig) -> None:
        if not config.api_key:
            raise ValueError(
                "API key required. Set GEMINI_API_KEY or LLM_API_KEY in .env"
            )
        self._config = config
        genai.configure(api_key=config.api_key)
        self._models: dict[str, genai.GenerativeModel] = {}

    def _get_model(self, model_name: str) -> genai.GenerativeModel:
        if model_name not in self._models:
            self._models[model_name] = genai.GenerativeModel(model_name)
        return self._models[model_name]

    def complete(self, prompt: str, *, model: str | None = None) -> str:
        resolved = model or self._config.requirement_extraction_model
        gemini_model = self._get_model(resolved)
        response = gemini_model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                temperature=self._config.temperature,
                max_output_tokens=self._config.max_tokens,
                response_mime_type="application/json",
            ),
        )
        text = response.text
        if not text:
            raise RuntimeError(f"Empty response from Gemini model {resolved}")
        return text.strip()
