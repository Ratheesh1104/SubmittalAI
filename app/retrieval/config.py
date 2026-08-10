"""Retrieval and compliance configuration."""

from __future__ import annotations

from dataclasses import dataclass

from config import RERANKER_MODEL


@dataclass(frozen=True)
class RetrievalConfig:
    bm25_top_k: int = 20
    vector_top_k: int = 20
    hybrid_top_k: int = 20
    rerank_top_k: int = 8
    bm25_weight: float = 0.40
    vector_weight: float = 0.60
    reranker_model: str = RERANKER_MODEL


@dataclass(frozen=True)
class ComplianceConfig:
    numeric_precheck_enabled: bool = True
    llm_confidence_threshold: float = 0.6
    requirement_extraction_model: str = "mock"
    compliance_check_model: str = "mock"

    @classmethod
    def from_llm(cls, llm_config) -> "ComplianceConfig":
        return cls(
            requirement_extraction_model=llm_config.requirement_extraction_model,
            compliance_check_model=llm_config.compliance_check_model,
        )
