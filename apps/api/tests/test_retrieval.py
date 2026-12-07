from app.retrieval import CrossEncoderReranker, HybridRetriever, RetrievalResult, code_from_query, embed, reciprocal_rank_fusion, vector_literal


def test_exact_code_parser_handles_alphanumeric_codes() -> None:
    assert code_from_query("What is price for CPT 99214?") == "99214"
    assert code_from_query("Check HCPCS G0471 please") == "G0471"
    assert code_from_query("NCCI 0001A and 0591T") == "0001A"


def test_hash_embedding_is_stable_and_normalized() -> None:
    first = embed("CPT 99214 office visit")
    assert first == embed("CPT 99214 office visit")
    assert round(sum(value * value for value in first), 6) == 1.0
    assert vector_literal(first).startswith("[")


def test_rrf_promotes_documents_supported_by_multiple_retrievers() -> None:
    scores = reciprocal_rank_fusion({"exact": ["code"], "sparse": ["code", "other"], "dense": ["other"]})
    assert scores["code"] > scores["other"]


def test_retriever_has_empty_fallback_without_database() -> None:
    retriever = HybridRetriever(database_url=None)
    assert retriever.available is False
    assert retriever.search("99214") == []


def test_cross_encoder_uses_deterministic_fallback_without_endpoint() -> None:
    candidates = [
        RetrievalResult("a", "unrelated", "fixture", None, 0.1),
        RetrievalResult("b", "99214 office visit", "fixture", "99214", 0.1),
    ]
    assert CrossEncoderReranker(endpoint=None).rerank("99214 office visit", candidates)[0].id == "b"
