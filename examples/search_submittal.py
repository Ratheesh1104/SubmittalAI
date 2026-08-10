"""Vector search — paste spec + submittal PDF paths, then query.

Run:
  python examples/search_submittal.py

You will be asked for:
  1. Spec PDF path
  2. Submittal PDF path
Then embeddings are generated and you can search (top 5 chunks).

Search tips:
  - Plain text  → searches submittal
  - spec: ...   → searches spec instead
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from config import CHROMA_PATH, EMBEDDING_MODEL, SQLITE_PATH


def _resolve_pdf_path(raw: str, label: str) -> Path:
    cleaned = raw.strip().strip('"').strip("'")
    if not cleaned:
        raise ValueError(f"{label} path cannot be empty.")
    path = Path(cleaned).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"{label} must be a .pdf file: {path}")
    return path


def _prompt_pdf_path(label: str) -> Path:
    while True:
        try:
            raw = input(f"{label} PDF path> ").strip()
            return _resolve_pdf_path(raw, label)
        except (ValueError, FileNotFoundError) as exc:
            print(f"  {exc}")
            print("  Try again.\n")


def _ingest_pdfs(
    spec_pdf: Path,
    submittal_pdf: Path,
) -> tuple[str, str, object, object]:
    from embeddings.embedder import Embedder
    from ingestion.pipeline import IngestionPipeline
    from retrieval.bm25_retriever import BM25Retriever
    from storage.sqlite_parent_store import SQLiteParentStore
    from vectordb.chroma_indexer import ChromaIndexer

    embedder = Embedder(EMBEDDING_MODEL)
    chroma = ChromaIndexer(CHROMA_PATH)
    for doc_type in ("SPEC", "SUBMITTAL"):
        try:
            chroma.collection.delete(where={"document_type": doc_type})
        except Exception:
            pass

    pipeline = IngestionPipeline(
        SQLiteParentStore(SQLITE_PATH),
        chroma,
        BM25Retriever(),
        embedder,
    )
    spec_id = pipeline.ingest(spec_pdf, "SPEC")
    submittal_id = pipeline.ingest(submittal_pdf, "SUBMITTAL")
    return spec_id, submittal_id, embedder, chroma


def _search(
    embedder,
    chroma,
    document_id: str,
    document_type: str,
    query: str,
    pdf_name: str,
    top_k: int = 5,
) -> None:
    embedding = embedder.encode([query])[0]
    result = chroma.query(
        embedding.tolist(),
        top_k=top_k,
        where={
            "$and": [
                {"document_id": document_id},
                {"document_type": document_type},
            ]
        },
    )

    ids = result.get("ids", [[]])[0]
    if not ids:
        print("No matching chunks found.")
        return

    docs = result["documents"][0]
    metas = result["metadatas"][0]
    distances = result["distances"][0]

    print(f"\nQuery: {query!r}")
    print(f"PDF: {pdf_name} ({document_type})")
    print("-" * 72)
    for rank, (_chunk_id, text, meta, dist) in enumerate(
        zip(ids, docs, metas, distances), start=1
    ):
        score = 1.0 - float(dist)
        page = meta.get("page_number", "?")
        preview = text.replace("\n", " ").strip()
        if len(preview) > 350:
            preview = preview[:350] + "..."
        preview = preview.encode("ascii", errors="replace").decode("ascii")
        print(f"\n[{rank}] score={score:.4f}  page=p.{page}")
        print(f"    {preview}")


def _parse_query(
    raw: str,
    spec_id: str,
    submittal_id: str,
    spec_name: str,
    submittal_name: str,
) -> tuple[str, str, str, str] | None:
    """Return (query, document_id, document_type, pdf_name) or None if empty."""
    text = raw.strip()
    if not text:
        return None
    lower = text.lower()
    if lower.startswith("spec:"):
        q = text[5:].strip()
        if not q:
            print("  Add text after 'spec:'")
            return None
        return q, spec_id, "SPEC", spec_name
    if lower.startswith("submittal:"):
        q = text[10:].strip()
        if not q:
            print("  Add text after 'submittal:'")
            return None
        return q, submittal_id, "SUBMITTAL", submittal_name
    return text, submittal_id, "SUBMITTAL", submittal_name


def main() -> None:
    print("Paste the full path to each PDF (quotes OK).\n")
    spec_pdf = _prompt_pdf_path("Spec")
    submittal_pdf = _prompt_pdf_path("Submittal")

    print(f"\nSpec:      {spec_pdf}")
    print(f"Submittal: {submittal_pdf}")
    print("\nGenerating embeddings (this may take a moment)...")

    spec_id, submittal_id, embedder, chroma = _ingest_pdfs(spec_pdf, submittal_pdf)
    print(f"Embeddings ready.")
    print(f"  Spec id:      {spec_id}")
    print(f"  Submittal id: {submittal_id}")
    print("\nEnter a search query.")
    print("  Default → submittal  |  prefix 'spec:' to search spec")
    print("  Empty line or 'exit' to quit.\n")

    while True:
        try:
            raw = input("Query> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if raw.lower() in {"exit", "quit", "q"}:
            break

        parsed = _parse_query(
            raw, spec_id, submittal_id, spec_pdf.name, submittal_pdf.name
        )
        if parsed is None:
            if not raw:
                break
            continue

        query, doc_id, doc_type, pdf_name = parsed
        _search(embedder, chroma, doc_id, doc_type, query, pdf_name)
        print()


if __name__ == "__main__":
    main()
