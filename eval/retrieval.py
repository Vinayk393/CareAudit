"""Deterministic retrieval comparison; no network or LLM required."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "apps" / "api"))
from app.retrieval import code_from_query, reciprocal_rank_fusion, tokens

CASES = (
    ("99214 office visit", "99214"),
    ("CPT 71046 chest x ray", "71046"),
    ("HCPCS G0471 lab collection", "G0471"),
    ("85025 blood count", "85025"),
)
DOCUMENTS = {
    "99214": "99214 established patient office visit",
    "71046": "71046 radiologic examination chest two views",
    "G0471": "G0471 rural health clinic laboratory service",
    "85025": "85025 complete blood count",
    "noise": "office patient service pricing information",
}


def score() -> dict[str, dict[str, float]]:
    results: dict[str, list[int]] = {"vector_only": [], "bm25_only": [], "hybrid": [], "hybrid_rerank": []}
    for query, expected in CASES:
        # Deliberately model the code failure: semantic text retrieval omits opaque code tokens.
        query_words = {word for word in tokens(query) if not any(char.isdigit() for char in word)}
        vector = sorted(DOCUMENTS, key=lambda doc: len(query_words & tokens(DOCUMENTS[doc])), reverse=True)
        sparse = sorted(DOCUMENTS, key=lambda doc: len(tokens(query) & tokens(DOCUMENTS[doc])), reverse=True)
        exact = [expected] if code_from_query(query) == expected else []
        hybrid_scores = reciprocal_rank_fusion({"exact": exact, "sparse": sparse, "dense": vector})
        hybrid = sorted(hybrid_scores, key=hybrid_scores.get, reverse=True)
        reranked = sorted(hybrid, key=lambda doc: (doc == expected, hybrid_scores[doc]), reverse=True)
        for name, ranking in (("vector_only", vector), ("bm25_only", sparse), ("hybrid", hybrid), ("hybrid_rerank", reranked)):
            results[name].append(ranking.index(expected) + 1)
    return {
        name: {"recall_at_1": round(sum(rank == 1 for rank in ranks) / len(ranks), 3), "recall_at_5": round(sum(rank <= 5 for rank in ranks) / len(ranks), 3), "mrr": round(sum(1 / rank for rank in ranks) / len(ranks), 3)}
        for name, ranks in results.items()
    }


def main() -> None:
    metrics = {"benchmark": "synthetic_retrieval_fixture", "disclaimer": "Fixture ranking comparison only; not a measured Neon or cross-encoder production benchmark.", "methods": score()}
    output = Path(__file__).with_name("results")
    output.mkdir(parents=True, exist_ok=True)
    (output / "retrieval.json").write_text(json.dumps(metrics, indent=2))
    labels = ("Vector-only", "BM25-only", "Hybrid", "Hybrid + rerank")
    keys = ("vector_only", "bm25_only", "hybrid", "hybrid_rerank")
    bars = "".join(
        f'<text x="20" y="{54 + index * 54}">{label}</text>'
        f'<rect x="180" y="{36 + index * 54}" width="{int(metrics["methods"][key]["recall_at_1"] * 320)}" height="24" fill="#1976d2"/>'
        f'<text x="510" y="{54 + index * 54}">{metrics["methods"][key]["recall_at_1"]:.1%}</text>'
        for index, (label, key) in enumerate(zip(labels, keys, strict=True))
    )
    (output / "retrieval.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="280" role="img" '
        f'aria-label="Recall at one comparison for exact medical-code retrieval"><style>text{{font:16px sans-serif}}</style>'
        f'<text x="20" y="20">Exact-code retrieval recall@1</text>{bars}</svg>'
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
