from decimal import Decimal
from datetime import UTC, datetime

from starlette.requests import Request

from app.runtime import AuditCache, AuditSession, DailyBudget, Metrics, RateLimiter, cache_key, client_ip
from app.schemas import Bill, BillLineItem


def test_cache_key_excludes_raw_bill_text() -> None:
    bill = Bill(line_items=(BillLineItem(line_number=1, code="99214", charge=Decimal("185")),), source_hash="e" * 64, extraction_complete=True)
    assert len(cache_key(bill)) == 64


def test_rate_limiter_rejects_excess_requests() -> None:
    limiter = RateLimiter(limit=2)
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is False


def test_rate_limiter_uses_redis_counter_when_available() -> None:
    class FakeRedis:
        def __init__(self) -> None:
            self.values: dict[str, int] = {}

        def incr(self, key: str) -> int:
            self.values[key] = self.values.get(key, 0) + 1
            return self.values[key]

        def expire(self, key: str, seconds: int) -> None:
            assert seconds == 60

    limiter = RateLimiter(limit=2)
    limiter._redis = FakeRedis()
    assert limiter.backend == "redis"
    assert limiter.allow("safe-identity") is True
    assert limiter.allow("safe-identity") is True
    assert limiter.allow("safe-identity") is False


def test_rate_limiter_falls_back_to_memory_when_redis_fails() -> None:
    class FailingRedis:
        def incr(self, key: str) -> int:
            raise RuntimeError("offline")

    limiter = RateLimiter(limit=1)
    limiter._redis = FailingRedis()
    assert limiter.allow("safe-identity") is True
    assert limiter.backend == "memory"
    assert limiter.allow("safe-identity") is False


def test_cache_returns_saved_value() -> None:
    cache = AuditCache()
    cache.put("key", {"result": "safe"})
    assert cache.get("key") == {"result": "safe"}


def test_cache_falls_back_to_memory_without_redis() -> None:
    cache = AuditCache(redis_url=None)
    assert cache.backend == "memory"
    cache.put("fixture", {"result": "safe"})
    assert cache.get("fixture") == {"result": "safe"}


def test_session_reports_expiry() -> None:
    bill = Bill(line_items=(BillLineItem(line_number=1, code="99214"),), source_hash="f" * 64, extraction_complete=True)
    assert AuditSession(bill=bill, expires_at=0).expired() is True


def test_daily_budget_resets_on_next_utc_day() -> None:
    budget = DailyBudget(max_calls=1)
    assert budget.allow(datetime(2026, 1, 1, tzinfo=UTC)) is True
    assert budget.allow(datetime(2026, 1, 1, tzinfo=UTC)) is False
    assert budget.allow(datetime(2026, 1, 2, tzinfo=UTC)) is True


def test_metrics_exposes_aggregate_latency_and_tokens_only() -> None:
    metrics = Metrics()
    metrics.observe_ttft(8)
    metrics.observe_stage("drafting", 20)
    metrics.input_tokens_total = 4
    metrics.output_tokens_total = 5
    metrics.cost_usd_total = 0.000003
    snapshot = metrics.snapshot()
    assert snapshot["ttft_ms_p50"] == 8
    assert snapshot["stage_drafting_ms_p95"] == 20
    assert snapshot["input_tokens_total"] == 4


def _request(headers: list[tuple[bytes, bytes]], peer: str = "10.0.0.1") -> Request:
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_client_ip_accepts_valid_cloudflare_header_only_when_trusted() -> None:
    request = _request([(b"cf-connecting-ip", b"198.51.100.5")])
    assert client_ip(request, True) == "198.51.100.5"
    assert client_ip(request, False) == "10.0.0.1"


def test_client_ip_counts_xff_from_right_of_trusted_proxies() -> None:
    request = _request([(b"x-forwarded-for", b"198.51.100.8, 203.0.113.4, 10.0.0.2")])
    assert client_ip(request, True, trusted_proxy_count=2) == "198.51.100.8"


def test_client_ip_rejects_spoofed_or_invalid_proxy_headers() -> None:
    invalid_cf = _request([(b"cf-connecting-ip", b"not-an-ip")])
    spoofed_xff = _request([(b"x-forwarded-for", b"198.51.100.9")])
    assert client_ip(invalid_cf, True) == "10.0.0.1"
    assert client_ip(spoofed_xff, True, trusted_proxy_count=1) == "10.0.0.1"
