"""Measure pgvector cosine-similarity EXPLAIN ANALYZE latency before vs. after indexing."""

from __future__ import annotations

import json
import os
import random
import statistics
from pathlib import Path

import psycopg

RESULT_PATH = Path("eval/results/pgvector_benchmark.json")
ROWS = 10_000
DIM = 384
QUERIES = 20


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(len(ordered) * pct) - 1))
    return round(ordered[idx], 3)


def _measure_queries(cur: psycopg.Cursor[tuple[object, ...]], queries: list[str]) -> tuple[float, float, str]:
    times: list[float] = []
    plan_node = ""
    for vec in queries:
        cur.execute(
            "EXPLAIN (ANALYZE, FORMAT JSON) "
            "SELECT id, code FROM retrieval_bench_tmp ORDER BY embedding <=> %s::vector LIMIT 5",
            (vec,),
        )
        row = cur.fetchone()
        assert row is not None
        plan = row[0][0]  # type: ignore[index]
        times.append(float(plan["Execution Time"]))
        plan_node = str(plan["Plan"].get("Node Type", ""))
        if "Plans" in plan["Plan"]:
            plan_node = f"{plan_node} -> {plan['Plan']['Plans'][0].get('Node Type', '')}"
    return round(statistics.median(times), 3), _percentile(times, 0.95), plan_node


def run_benchmark() -> dict[str, object]:
    dsn = os.getenv("DATABASE_URL", "postgresql://careaudit:careaudit@postgres:5432/careaudit")
    rng = random.Random(20261213)
    vectors = []
    for i in range(ROWS):
        vals = [round(rng.uniform(-1.0, 1.0), 4) for _ in range(DIM)]
        vectors.append((f"C{i:05d}", "[" + ",".join(map(str, vals)) + "]"))
    query_vecs = [vectors[rng.randrange(ROWS)][1] for _ in range(QUERIES)]

    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute("DROP TABLE IF EXISTS retrieval_bench_tmp")
            cur.execute(f"CREATE TABLE retrieval_bench_tmp (id serial PRIMARY KEY, code text NOT NULL, embedding vector({DIM}) NOT NULL)")
            with cur.copy("COPY retrieval_bench_tmp (code, embedding) FROM STDIN") as copy:
                for code, vec in vectors:
                    copy.write_row((code, vec))
            cur.execute("ANALYZE retrieval_bench_tmp")

            before_p50, before_p95, before_plan = _measure_queries(cur, query_vecs)

            cur.execute("CREATE INDEX retrieval_bench_ivfflat_idx ON retrieval_bench_tmp USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)")
            cur.execute("ANALYZE retrieval_bench_tmp")
            ivf_p50, ivf_p95, ivf_plan = _measure_queries(cur, query_vecs)

            cur.execute("DROP INDEX retrieval_bench_ivfflat_idx")
            cur.execute("CREATE INDEX retrieval_bench_hnsw_idx ON retrieval_bench_tmp USING hnsw (embedding vector_cosine_ops)")
            cur.execute("ANALYZE retrieval_bench_tmp")
            hnsw_p50, hnsw_p95, hnsw_plan = _measure_queries(cur, query_vecs)

            cur.execute("DROP TABLE IF EXISTS retrieval_bench_tmp")

    result: dict[str, object] = {
        "environment": "Docker pgvector/pgvector:pg16",
        "rows": ROWS,
        "dimensions": DIM,
        "queries": QUERIES,
        "before_index": {"plan": before_plan, "p50_ms": before_p50, "p95_ms": before_p95},
        "ivfflat_lists_100": {"plan": ivf_plan, "p50_ms": ivf_p50, "p95_ms": ivf_p95},
        "hnsw": {"plan": hnsw_plan, "p50_ms": hnsw_p50, "p95_ms": hnsw_p95},
        "hnsw_speedup_p50": round(before_p50 / hnsw_p50, 2) if hnsw_p50 else 0.0,
    }
    RESULT_PATH.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
