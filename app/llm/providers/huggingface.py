"""Local HuggingFace inference with lazy model loading."""

from __future__ import annotations

import threading

from llm.config import LLMConfig


class HuggingFaceClient:
    """Loads the model once on first call; reuses across requests."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._lock = threading.Lock()
        self._pipeline = None
        self._loaded_model_id: str | None = None

    def complete(self, prompt: str, *, model: str | None = None) -> str:
        resolved = model or self._config.requirement_extraction_model
        pipe = self._ensure_pipeline(resolved)
        outputs = pipe(
            prompt,
            max_new_tokens=self._config.max_tokens,
            temperature=max(self._config.temperature, 1e-6),
            do_sample=self._config.temperature > 0,
            return_full_text=False,
        )
        text = outputs[0]["generated_text"].strip()
        if not text:
            raise RuntimeError(f"Empty response from HF model {resolved}")
        return text

    def _ensure_pipeline(self, model_id: str):
        with self._lock:
            if self._pipeline is not None and self._loaded_model_id == model_id:
                return self._pipeline

            try:
                import torch
                from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
            except ImportError as exc:
                raise ImportError(
                    "HuggingFace provider requires: pip install transformers torch "
                    "(optional 4-bit: pip install bitsandbytes)"
                ) from exc

            tokenizer = AutoTokenizer.from_pretrained(
                model_id,
                token=self._config.api_key,
                trust_remote_code=self._config.hf_trust_remote_code,
            )
            model_kwargs: dict = {
                "token": self._config.api_key,
                "trust_remote_code": self._config.hf_trust_remote_code,
            }

            if self._config.hf_load_in_4bit:
                try:
                    from transformers import BitsAndBytesConfig
                    model_kwargs["quantization_config"] = BitsAndBytesConfig(
                        load_in_4bit=True,
                        bnb_4bit_compute_dtype=torch.float16,
                    )
                    model_kwargs["device_map"] = "auto"
                except ImportError:
                    model_kwargs["torch_dtype"] = torch.float16
                    model_kwargs["device_map"] = self._config.hf_device
            else:
                model_kwargs["torch_dtype"] = torch.float16
                model_kwargs["device_map"] = self._config.hf_device

            model = AutoModelForCausalLM.from_pretrained(model_id, **model_kwargs)
            self._pipeline = pipeline(
                "text-generation",
                model=model,
                tokenizer=tokenizer,
            )
            self._loaded_model_id = model_id
            return self._pipeline
