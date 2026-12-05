"""PII-safe in-process runtime helpers for the public API."""

import hashlib
import time
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal

from app.schemas import Bill


@dataclass
class Metrics:
    audits_total: int = 0
    cache_hits_total: int = 0
    stages_total: int = 0

    def snapshot(self) -> dict[str, int]:
        return {"audits_total": self.audits_total, "cache_hits_total": self.cache_hits_total, "stages_total": self.stages_total}


def cache_key(bill: Bill) -> str:
    normalized = "|".join(
        f"{item.code}:{','.join(item.modifiers)}:{item.units}:{item.charge or Decimal('0')}" for item in bill.line_items
    )
    return hashlib.sha256(f"{bill.hospital_name or ''}|{normalized}".encode()).hexdigest()


@dataclass
class AuditCache:
    ttl_seconds: int = 900
    values: dict[str, tuple[float, object]] = field(default_factory=dict)

    def get(self, key: str) -> object | None:
        cached = self.values.get(key)
        if cached is None or cached[0] < time.monotonic():
            self.values.pop(key, None)
            return None
        return cached[1]

    def put(self, key: str, value: object) -> None:
        self.values[key] = (time.monotonic() + self.ttl_seconds, value)


@dataclass
class RateLimiter:
    limit: int = 30
    window_seconds: int = 60
    events: dict[str, deque[float]] = field(default_factory=dict)

    def allow(self, identity: str) -> bool:
        now = time.monotonic()
        queue = self.events.setdefault(identity, deque())
        while queue and queue[0] <= now - self.window_seconds:
            queue.popleft()
        if len(queue) >= self.limit:
            return False
        queue.append(now)
        return True
