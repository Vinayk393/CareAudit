from decimal import Decimal
from datetime import UTC, datetime

from app.runtime import AuditCache, AuditSession, DailyBudget, Metrics, RateLimiter, cache_key
from app.schemas import Bill, BillLineItem


def test_cache_key_excludes_raw_bill_text() -> None:
    bill = Bill(line_items=(BillLineItem(line_number=1, code="99214", charge=Decimal("185")),), source_hash="e" * 64, extraction_complete=True)
    assert len(cache_key(bill)) == 64


def test_rate_limiter_rejects_excess_requests() -> None:
    limiter = RateLimiter(limit=2)
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is False


def test_cache_returns_saved_value() -> None:
    cache = AuditCache()
    cache.put("key", {"result": "safe"})
    assert cache.get("key") == {"result": "safe"}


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
