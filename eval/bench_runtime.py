"""Reproducible Redis cache, rate-limiter burst, and OTel stage-latency benchmark."""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path
from uuid import uuid4

API_DIR = Path(__file__).resolve().parents[1] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.llm import MockLLMClient  # noqa: E402
from app.runtime import AuditCache, DailyBudget, Metrics, RateLimiter  # noqa: E402

from io import BytesIO
from reportlab.pdfgen import canvas  # noqa: E402

RESULT_PATH = Path("eval/results/runtime_benchmark.json")


def _sample_pdf_bytes() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf)
    y = 760
    for line in [
        "02/14/2026",
        "99285 1 $2450.00 Emergency department visit level 5",
        "99285 1 $2450.00 Emergency department visit level 5",
        "80053 1 $420.00 Comprehensive metabolic panel",
        "80048 1 $310.00 Basic metabolic panel",
    ]:
        c.drawString(50, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(len(ordered) * pct) - 1))
    return round(ordered[idx], 2)


def _extract_done_telemetry(sse_body: str) -> dict[str, object]:
    for chunk in sse_body.split("\n\n"):
        if chunk.startswith("event: done\n"):
            data_line = chunk.splitlines()[1].removeprefix("data: ")
            payload = json.loads(data_line)
            return dict(payload.get("telemetry", {}))
    return {}


def run_benchmark() -> dict[str, object]:
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")
    cache = AuditCache(ttl_seconds=300, redis_url=redis_url)
    if cache._redis is not None:
        cache._redis.flushdb()  # type: ignore[attr-defined]

    main.cache = cache
    main.metric_store = Metrics()
    main.llm_client = MockLLMClient()
    main.daily_budget = DailyBudget(max_calls=500)
    main.limiter = RateLimiter(limit=30, window_seconds=60, redis_url=redis_url)
    client = TestClient(main.app)

    # 1. Redis cache hit vs miss benchmark: 20 unique bills x 6 requests = 120 requests (20 miss, 100 hit)
    bills = [
        f"02/14/2026\n99285 1 ${2000 + i * 10}.00 Emergency visit\n99285 1 ${2000 + i * 10}.00 Emergency visit\n80053 1 $420.00 CMP\n80048 1 $310.00 BMP"
        for i in range(20)
    ]
    hit_latencies: list[float] = []
    miss_latencies: list[float] = []
    ttft_values: list[float] = []

    for round_idx in range(6):
        for bill_text in bills:
            created = client.post("/audits", json={"redacted_text": bill_text, "acknowledged_third_party_processing": False})
            assert created.status_code == 200
            audit_id = created.json()["audit_id"]
            t0 = time.monotonic()
            res = client.post(f"/audits/{audit_id}/confirm")
            elapsed_ms = (time.monotonic() - t0) * 1000
            assert res.status_code == 200
            tel = _extract_done_telemetry(res.text)
            ttft_values.append(float(tel.get("ttft_ms", 0.0)))
            if tel.get("cache_status") == "HIT":
                hit_latencies.append(elapsed_ms)
            else:
                miss_latencies.append(elapsed_ms)

    # 2. PDF extraction + span breakdown (20 runs)
    pdf_bytes = _sample_pdf_bytes()
    for _ in range(20):
        res = client.post("/extract-pdf", files={"file": ("sample-er-bill.pdf", pdf_bytes, "application/pdf")})
        assert res.status_code == 200

    # 3. Rate-limiter burst test (30 sustained + 20 burst = 50 requests from 1 synthetic IP)
    burst_limiter = RateLimiter(limit=30, window_seconds=60, redis_url=redis_url)
    main.limiter = burst_limiter
    burst_ip = f"198.51.100.{uuid4().int % 200 + 1}"
    sustained_ok = 0
    sustained_429 = 0
    burst_ok = 0
    burst_429 = 0
    reject_latencies: list[float] = []
    sustained_t0 = time.monotonic()
    for idx in range(50):
        t0 = time.monotonic()
        res = client.post(
            "/audits",
            headers={"cf-connecting-ip": burst_ip} if main.TRUST_PROXY_HEADERS else {},
            json={"redacted_text": bills[idx % len(bills)], "acknowledged_third_party_processing": True},
        )
        # TestClient uses 127.0.0.1 when TRUST_PROXY_HEADERS=false; all 50 share the same identity.
        elapsed_ms = (time.monotonic() - t0) * 1000
        if idx < 30:
            if res.status_code == 200:
                sustained_ok += 1
            elif res.status_code == 429:
                sustained_429 += 1
        else:
            if res.status_code == 200:
                burst_ok += 1
            elif res.status_code == 429:
                burst_429 += 1
                reject_latencies.append(elapsed_ms)
    sustained_rps = round(30 / max(0.001, time.monotonic() - sustained_t0), 1)

    snapshot = main.metric_store.snapshot()
    total_cache_reqs = len(hit_latencies) + len(miss_latencies)
    result: dict[str, object] = {
        "environment": f"Docker Compose API + Redis ({cache.backend})",
        "cache_benchmark": {
            "backend": cache.backend,
            "total_requests": total_cache_reqs,
            "hits": len(hit_latencies),
            "misses": len(miss_latencies),
            "hit_rate_pct": round((len(hit_latencies) / total_cache_reqs) * 100, 2) if total_cache_reqs else 0.0,
            "hit_p50_ms": round(statistics.median(hit_latencies), 2) if hit_latencies else 0.0,
            "hit_p95_ms": _percentile(hit_latencies, 0.95),
            "miss_p50_ms": round(statistics.median(miss_latencies), 2) if miss_latencies else 0.0,
            "miss_p95_ms": _percentile(miss_latencies, 0.95),
            "ttft_p50_ms": round(statistics.median(ttft_values), 2) if ttft_values else 0.0,
            "ttft_p95_ms": _percentile(ttft_values, 0.95),
        },
        "rate_limit_benchmark": {
            "backend": burst_limiter.backend,
            "limit_per_window": 30,
            "window_seconds": 60,
            "sustained_requests": 30,
            "sustained_200": sustained_ok,
            "sustained_429": sustained_429,
            "burst_requests": 20,
            "burst_200": burst_ok,
            "burst_429": burst_429,
            "sustained_rps": sustained_rps,
            "reject_429_p95_ms": _percentile(reject_latencies, 0.95),
        },
        "otel_stage_breakdown_ms": {
            "pdf_extraction_p50": snapshot.get("stage_pdf_extraction_ms_p50", 0.0),
            "pdf_extraction_p95": snapshot.get("stage_pdf_extraction_ms_p95", 0.0),
            "pii_redaction_p50": snapshot.get("stage_pii_redaction_ms_p50", 0.0),
            "pii_redaction_p95": snapshot.get("stage_pii_redaction_ms_p95", 0.0),
            "retrieval_p50": snapshot.get("stage_retrieval_ms_p50", 0.0),
            "retrieval_p95": snapshot.get("stage_retrieval_ms_p95", 0.0),
            "auditing_p50": snapshot.get("stage_auditing_ms_p50", 0.0),
            "auditing_p95": snapshot.get("stage_auditing_ms_p95", 0.0),
            "drafting_p50": snapshot.get("stage_drafting_ms_p50", 0.0),
            "drafting_p95": snapshot.get("stage_drafting_ms_p95", 0.0),
            "ttft_p50": snapshot.get("ttft_ms_p50", 0.0),
        },
        "trace_diagnosed_bottleneck": (
            "Pre-fix trace inspection showed cache.get() in confirm_audit ran after verify_codes, "
            "audit_rules, and llm_client.draft, so cache hits still paid full pipeline latency. "
            "Short-circuiting confirm_audit on cache HIT eliminated redundant retrieval and LLM calls."
        ),
    }
    RESULT_PATH.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
