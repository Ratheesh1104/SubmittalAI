"""Build the configured LLM client (lazy provider imports)."""

from __future__ import annotations

from llm.client import LLMClient
from llm.config import LLMConfig, load_llm_config
from llm.providers.gemini import GeminiClient
from llm.providers.huggingface import HuggingFaceClient
from llm.providers.mock import MockLLMClient
from llm.providers.openai_compat import OpenAICompatClient


def build_llm_client(config: LLMConfig | None = None) -> LLMClient:
    cfg = config or load_llm_config()

    if cfg.provider == "mock":
        return MockLLMClient()
    if cfg.provider == "nvidia":
        return OpenAICompatClient(cfg)
    if cfg.provider == "gemini":
        return GeminiClient(cfg)
    if cfg.provider == "huggingface":
        return HuggingFaceClient(cfg)

    raise ValueError(f"Unsupported LLM provider: {cfg.provider}")
