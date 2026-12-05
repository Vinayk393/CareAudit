from decimal import Decimal

from app.runtime import AuditCache, AuditSession, RateLimiter, cache_key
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
