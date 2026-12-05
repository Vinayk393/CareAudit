"""PII-safe audit API and streaming stage events."""

import json
from collections.abc import Iterator
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agent import audit_rules, draft_appeal, verify_codes
from app.extraction import extract_bill
from app.runtime import AuditCache, Metrics, RateLimiter, cache_key
from app.schemas import Bill


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    redacted_text: str = Field(min_length=1, max_length=100_000)


metric_store = Metrics()
cache = AuditCache()
limiter = RateLimiter()
sessions: dict[str, object] = {}
app = FastAPI(title="CareAudit API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Return a deliberately PII-free health status."""
    return {"status": "ok", "service": "careaudit-api"}


@app.get("/metrics")
def metrics() -> dict[str, int]:
    """Placeholder for the public, PII-free metrics surface."""
    return metric_store.snapshot()


def sse(event: str, payload: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


@app.post("/audits")
def create_audit(request: AuditRequest, http_request: Request) -> dict[str, object]:
    identity = http_request.client.host if http_request.client else "unknown"
    if not limiter.allow(identity):
        raise HTTPException(status_code=429, detail="Please wait before starting another audit.")
    bill = extract_bill(request.redacted_text)
    audit_id = str(uuid4())
    sessions[audit_id] = bill
    metric_store.audits_total += 1
    metric_store.stages_total += 1
    return {"audit_id": audit_id, "stage": "awaiting_confirmation", "bill": bill.model_dump(mode="json")}


@app.post("/audits/{audit_id}/confirm")
def confirm_audit(audit_id: str) -> StreamingResponse:
    session = sessions.get(audit_id)
    bill = session if isinstance(session, Bill) else None
    if bill is None:
        raise HTTPException(status_code=404, detail="Audit session not found.")

    def events() -> Iterator[str]:
        yield sse("verifying", {"stage": "verifying"})
        verified = verify_codes({"bill": bill, "confirmed": True, "known_codes": {item.code for item in bill.line_items}})
        yield sse("bundling", {"stage": "bundling"})
        audited = audit_rules({"bill": bill, **verified})
        yield sse("drafting", {"stage": "drafting"})
        complete = draft_appeal(audited)
        key = cache_key(bill)
        if cache.get(key) is not None:
            metric_store.cache_hits_total += 1
        else:
            cache.put(key, complete)
        metric_store.stages_total += 3
        yield sse("done", {"stage": "done", "findings": [item.model_dump(mode="json") for item in complete["findings"]], "draft": complete["draft"]})

    return StreamingResponse(events(), media_type="text/event-stream")

