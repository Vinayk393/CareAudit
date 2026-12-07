"""PII-safe in-process runtime helpers for the public API."""

import hashlib
import json
import statistics
import time
import ipaddress
import os
from datetime import UTC, datetime
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal

from fastapi import Request

from app.schemas import Bill


_ENV_DEFAULT = object()


@dataclass
class Metrics:
    audits_total: int = 0
    cache_hits_total: int = 0
    stages_total: int = 0
    latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=500))
    ttft_ms: deque[float] = field(default_factory=lambda: deque(maxlen=500))
    stage_latencies_ms: dict[str, deque[float]] = field(default_factory=dict)
    input_tokens_total: int = 0
    output_tokens_total: int = 0
    cost_usd_total: float = 0.0

    def observe_latency(self, milliseconds: float) -> None:
        self.latencies_ms.append(milliseconds)

    def observe_ttft(self, milliseconds: float) -> None:
        self.ttft_ms.append(milliseconds)

    def observe_stage(self, stage: str, milliseconds: float) -> None:
        self.stage_latencies_ms.setdefault(stage, deque(maxlen=500)).append(milliseconds)

    @staticmethod
    def _percentile(values: deque[float], percentile: float) -> float:
        ordered = sorted(values)
        return round(ordered[max(0, int(len(ordered) * percentile) - 1)], 2) if ordered else 0.0

    def snapshot(self) -> dict[str, float | int]:
        values = sorted(self.latencies_ms)
        p95 = values[max(0, int(len(values) * 0.95) - 1)] if values else 0.0
        return {
            "audits_total": self.audits_total,
            "cache_hits_total": self.cache_hits_total,
            "cache_hit_rate": round(self.cache_hits_total / self.audits_total, 4) if self.audits_total else 0.0,
            "stages_total": self.stages_total,
            "ttft_ms_p50": round(statistics.median(self.ttft_ms), 2) if self.ttft_ms else 0.0,
            "latency_ms_p95": round(p95, 2),
            "input_tokens_total": self.input_tokens_total,
            "output_tokens_total": self.output_tokens_total,
            "cost_usd_total": round(self.cost_usd_total, 8),
            **{
                f"stage_{stage}_ms_p50": round(statistics.median(values), 2) if values else 0.0
                for stage, values in self.stage_latencies_ms.items()
            },
            **{
                f"stage_{stage}_ms_p95": self._percentile(values, 0.95)
                for stage, values in self.stage_latencies_ms.items()
            },
        }


def cache_key(bill: Bill) -> str:
    normalized = "|".join(
        f"{item.code}:{','.join(item.modifiers)}:{item.units}:{item.charge or Decimal('0')}" for item in bill.line_items
    )
    return hashlib.sha256(f"{bill.hospital_name or ''}|{normalized}".encode()).hexdigest()


@dataclass
class AuditCache:
    ttl_seconds: int = 900
    values: dict[str, tuple[float, object]] = field(default_factory=dict)
    redis_url: str | None | object = _ENV_DEFAULT

    def __post_init__(self) -> None:
        self._redis: object | None = None
        url = os.getenv("REDIS_URL") if self.redis_url is _ENV_DEFAULT else self.redis_url
        if not url:
            return
        try:
            import redis
            client = redis.Redis.from_url(url, socket_connect_timeout=0.25, socket_timeout=0.25)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def get(self, key: str) -> object | None:
        if self._redis is not None:
            try:
                value = self._redis.get(f"careaudit:{key}")  # type: ignore[attr-defined]
                return json.loads(value) if value else None
            except Exception:
                self._redis = None
        cached = self.values.get(key)
        if cached is None or cached[0] < time.monotonic():
            self.values.pop(key, None)
            return None
        return cached[1]

    def put(self, key: str, value: object) -> None:
        if self._redis is not None:
            try:
                self._redis.setex(f"careaudit:{key}", self.ttl_seconds, json.dumps(value, default=str))  # type: ignore[attr-defined]
                return
            except Exception:
                self._redis = None
        self.values[key] = (time.monotonic() + self.ttl_seconds, value)


@dataclass
class RateLimiter:
    limit: int = 30
    window_seconds: int = 60
    events: dict[str, deque[float]] = field(default_factory=dict)
    redis_url: str | None | object = None

    def __post_init__(self) -> None:
        self._redis: object | None = None
        url = self.redis_url
        if not url:
            return
        try:
            import redis
            client = redis.Redis.from_url(url, socket_connect_timeout=0.25, socket_timeout=0.25)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def allow(self, identity: str) -> bool:
        if self._redis is not None:
            try:
                bucket = int(time.time() // self.window_seconds)
                key = f"careaudit:rate:{identity}:{bucket}"
                count = int(self._redis.incr(key))  # type: ignore[attr-defined]
                if count == 1:
                    self._redis.expire(key, self.window_seconds)  # type: ignore[attr-defined]
                return count <= self.limit
            except Exception:
                self._redis = None
        now = time.monotonic()
        queue = self.events.setdefault(identity, deque())
        while queue and queue[0] <= now - self.window_seconds:
            queue.popleft()
        if len(queue) >= self.limit:
            return False
        queue.append(now)
        return True


@dataclass
class DailyBudget:
    max_calls: int = 100
    day: str = ""
    calls: int = 0

    def allow(self, now: datetime | None = None) -> bool:
        current_day = (now or datetime.now(UTC)).date().isoformat()
        if current_day != self.day:
            self.day, self.calls = current_day, 0
        if self.calls >= self.max_calls:
            return False
        self.calls += 1
        return True


@dataclass
class AuditSession:
    bill: Bill
    expires_at: float
    acknowledged_third_party_processing: bool = False

    def expired(self) -> bool:
        return time.monotonic() >= self.expires_at


def client_ip(request: Request, trust_proxy_headers: bool, trusted_proxy_count: int = 1) -> str:
    if trust_proxy_headers:
        cloudflare_ip = request.headers.get("cf-connecting-ip", "").strip()
        try:
            return str(ipaddress.ip_address(cloudflare_ip))
        except ValueError:
            forwarded = [value.strip() for value in request.headers.get("x-forwarded-for", "").split(",") if value.strip()]
            if len(forwarded) > trusted_proxy_count:
                candidate = forwarded[-(trusted_proxy_count + 1)]
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    pass
    return request.client.host if request.client else "unknown"
