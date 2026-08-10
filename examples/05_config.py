"""Example 5: RetrievalConfig + ComplianceConfig."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from llm.config import load_llm_config
from retrieval.config import ComplianceConfig, RetrievalConfig


def main() -> None:
    llm_config = load_llm_config()
    retrieval = RetrievalConfig()
    compliance = ComplianceConfig.from_llm(llm_config)
    print(f"LLM provider: {llm_config.provider}")
    print(f"Hybrid top-k: {retrieval.hybrid_top_k}, rerank top-k: {retrieval.rerank_top_k}")
    print(f"Numeric precheck: {compliance.numeric_precheck_enabled}")
    print(f"Confidence threshold: {compliance.llm_confidence_threshold}")


if __name__ == "__main__":
    main()
