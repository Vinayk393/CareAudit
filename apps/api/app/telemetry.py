"""Optional OpenTelemetry spans with a strict PII-safe attribute allowlist."""

from contextlib import contextmanager
from typing import Iterator

try:
    from opentelemetry import trace
except ImportError:  # pragma: no cover
    trace = None


@contextmanager
def stage_span(name: str, **attributes: object) -> Iterator[None]:
    """Trace timing metadata only; raw bill text and identifiers are rejected."""
    allowed = {"cache_status", "cache_backend", "model_id", "error_code", "token_count"}
    safe = {key: value for key, value in attributes.items() if key in allowed}
    if trace is None:
        yield
        return
    with trace.get_tracer("careaudit").start_as_current_span(f"audit.{name}") as span:
        for key, value in safe.items():
            span.set_attribute(key, value)
        yield
