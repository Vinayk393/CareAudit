"""Code-aware hybrid retrieval with explicit deterministic local fallbacks."""

import hashlib
import math
import os
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import psycopg


TOKEN = re.compile(r"[A-Z0-9]+", re.I)
CODE = re.compile(r"\b(?:[A-Z]\d{4}|\d{5}|\d{4}[A-Z]|[A-Z]\d{3,5})\b", re.I)
DIMENSIONS = 64


@dataclass(frozen=True)
class RetrievalResult:
    id: str
    content: str
    source_ref: str
    code: str | None
    score: float


def tokens(text: str) -> set[str]:
    return {match.group(0).upper() for match in TOKEN.finditer(text)}


def code_from_query(query: str) -> str | None:
    match = CODE.search(query)
    return match.group(0).upper() if match else None


def embed(text: str, dimensions: int = DIMENSIONS) -> list[float]:
    """Stable hashing embedding for local/CI; BGE may replace this via env later."""
    vector = [0.0] * dimensions
    for token in tokens(text):
        bucket = int(hashlib.sha256(token.encode()).hexdigest(), 16) % dimensions
        vector[bucket] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def vector_literal(vector: Iterable[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"


def reciprocal_rank_fusion(rankings: dict[str, list[str]], k: int = 60) -> dict[str, float]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings.values():
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] += 1 / (k + rank)
    return dict(scores)


def lexical_rerank(query: str, candidates: list[RetrievalResult]) -> list[RetrievalResult]:
    query_tokens = tokens(query)
    return sorted(
        candidates,
        key=lambda candidate: (len(query_tokens & tokens(candidate.content)), candidate.score),
        reverse=True,
    )


class HybridRetriever:
    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or os.environ["DATABASE_URL"]

    def index_prices(self) -> int:
        schema_path = os.path.join(os.path.dirname(__file__), "data", "schema.sql")
        with psycopg.connect(self.database_url) as connection:
            with open(schema_path) as schema_file:
                connection.execute(schema_file.read())
            connection.execute("TRUNCATE retrieval_chunks")
            with connection.cursor() as cursor:
                rows = cursor.execute(
                    """SELECT p.id, p.code, p.description, p.gross, p.cash, p.negotiated,
                              p.source_file, p.source_row, h.name
                       FROM prices p JOIN hospitals h ON h.id = p.hospital_id"""
                ).fetchall()
                for price_id, code, description, gross, cash, negotiated, source_file, source_row, hospital in rows:
                    content = " ".join(
                        str(part)
                        for part in (hospital, code, description, f"gross {gross}" if gross else None,
                                     f"cash {cash}" if cash else None, f"negotiated {negotiated}" if negotiated else None)
                        if part
                    )
                    chunk_id = f"price:{price_id}"
                    cursor.execute(
                        """INSERT INTO retrieval_chunks
                           (id, source_kind, source_ref, code, content, search_vector, embedding)
                           VALUES (%s, 'price', %s, %s, %s, to_tsvector('english', %s), %s::vector)""",
                        (chunk_id, f"{source_file}:{source_row}", code, content, content, vector_literal(embed(content))),
                    )
            connection.commit()
            return len(rows)

    def search(self, query: str, limit: int = 8) -> list[RetrievalResult]:
        code = code_from_query(query)
        query_vector = vector_literal(embed(query))
        with psycopg.connect(self.database_url) as connection, connection.cursor() as cursor:
            exact: list[tuple[Any, ...]] = []
            ncci_results: list[RetrievalResult] = []
            if code:
                exact = cursor.execute(
                    "SELECT id, content, source_ref, code FROM retrieval_chunks WHERE code = %s LIMIT %s", (code, limit)
                ).fetchall()
                ncci_rows = cursor.execute(
                    """SELECT code_1, code_2, modifier_indicator, source_file, source_row
                       FROM ncci_ptp_edits WHERE code_1 = %s OR code_2 = %s LIMIT %s""",
                    (code, code, limit),
                ).fetchall()
                ncci_results = [
                    RetrievalResult(
                        id=f"ncci:{source_file}:{source_row}",
                        content=f"NCCI PTP edit {code_1}/{code_2}; modifier indicator {modifier}",
                        source_ref=f"{source_file}:{source_row}",
                        code=code,
                        score=1.0,
                    )
                    for code_1, code_2, modifier, source_file, source_row in ncci_rows
                ]
            sparse = cursor.execute(
                """SELECT id, content, source_ref, code FROM retrieval_chunks
                   WHERE search_vector @@ websearch_to_tsquery('english', %s)
                   ORDER BY ts_rank_cd(search_vector, websearch_to_tsquery('english', %s)) DESC LIMIT %s""",
                (query, query, limit),
            ).fetchall()
            dense = cursor.execute(
                """SELECT id, content, source_ref, code FROM retrieval_chunks
                   ORDER BY embedding <=> %s::vector LIMIT %s""",
                (query_vector, limit),
            ).fetchall()
        by_id = {row[0]: row for row in [*exact, *sparse, *dense]}
        fused = reciprocal_rank_fusion(
            {"exact": [row[0] for row in exact], "sparse": [row[0] for row in sparse], "dense": [row[0] for row in dense]}
        )
        candidates = [
            RetrievalResult(
                id=str(by_id[item_id][0]),
                content=str(by_id[item_id][1]),
                source_ref=str(by_id[item_id][2]),
                code=str(by_id[item_id][3]) if by_id[item_id][3] is not None else None,
                score=fused[item_id],
            )
            for item_id in fused
        ]
        return [*ncci_results, *lexical_rerank(query, candidates)][:limit]


def run_index() -> None:
    count = HybridRetriever().index_prices()
    print({"indexed_chunks": count})
