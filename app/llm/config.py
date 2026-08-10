"""LLM provider configuration loaded from environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

from dotenv import load_dotenv

LLMProvider = Literal["mock", "nvidia", "gemini", "huggingface"]

_DEFAULT_NVIDIA_URL = "https://integrate.api.nvidia.com/v1"
_DEFAULT_NEMOTRON = "nvidia/nemotron-4-340b-instruct"
_DEFAULT_GEMINI = "gemini-2.0-flash"


@dataclass(frozen=True)
class LLMConfig:
    provider: LLMProvider
    requirement_extraction_model: str
    compliance_check_model: str
    api_key: str | None = None
    base_url: str | None = None
    temperature: float = 0.0
    max_tokens: int = 4096
    hf_device: str = "cpu"
    hf_load_in_4bit: bool = True
    hf_trust_remote_code: bool = False


def load_llm_config() -> LLMConfig:
    load_dotenv()

    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider not in ("mock", "nvidia", "gemini", "huggingface"):
        raise ValueError(
            f"Invalid LLM_PROVIDER={provider!r}. "
            "Use: mock | nvidia | gemini | huggingface"
        )

    extraction = os.getenv("REQUIREMENT_EXTRACTION_MODEL", "")
    compliance = os.getenv("COMPLIANCE_CHECK_MODEL", "")

    if not extraction or not compliance:
        defaults = _default_models(provider)
        extraction = extraction or defaults[0]
        compliance = compliance or defaults[1]

    return LLMConfig(
        provider=provider,  # type: ignore[arg-type]
        requirement_extraction_model=extraction,
        compliance_check_model=compliance,
        api_key=_resolve_api_key(provider),
        base_url=os.getenv("LLM_BASE_URL") or _default_base_url(provider),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.0")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
        hf_device=os.getenv("HF_DEVICE", "cpu"),
        hf_load_in_4bit=os.getenv("HF_LOAD_IN_4BIT", "true").lower() == "true",
        hf_trust_remote_code=os.getenv("HF_TRUST_REMOTE_CODE", "false").lower() == "true",
    )


def _default_models(provider: str) -> tuple[str, str]:
    if provider == "nvidia":
        return _DEFAULT_NEMOTRON, _DEFAULT_NEMOTRON
    if provider == "gemini":
        return _DEFAULT_GEMINI, _DEFAULT_GEMINI
    if provider == "huggingface":
        model = os.getenv("HF_MODEL_ID", _DEFAULT_NEMOTRON)
        return model, model
    return "mock", "mock"


def _default_base_url(provider: str) -> str | None:
    if provider == "nvidia":
        return _DEFAULT_NVIDIA_URL
    return None


def _resolve_api_key(provider: str) -> str | None:
    if provider == "nvidia":
        return os.getenv("NVIDIA_API_KEY") or os.getenv("LLM_API_KEY")
    if provider == "gemini":
        return os.getenv("GEMINI_API_KEY") or os.getenv("LLM_API_KEY")
    if provider == "huggingface":
        return os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
    return None
