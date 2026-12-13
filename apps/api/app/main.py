"""PII-safe audit API and streaming stage events."""

import json
import os
import time
from collections.abc import Awaitable, Callable, Iterator
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agent import audit_rules, draft_appeal, verify_codes
from app.audit_logging import log_event
from app.extraction import extract_bill
from app.llm import LLMClient, QuotaExceeded, reference_cost_usd
from app.price_rules import search_published_prices
from app.privacy import normalized_prompt
from app.pdf_extraction import MAX_PDF_BYTES, PDFExtractionError, extract_pdf_bill
from app.runtime import AuditCache, AuditSession, DailyBudget, Metrics, RateLimiter, cache_key, client_ip
from app.telemetry import stage_span


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    redacted_text: str = Field(min_length=1, max_length=100_000)
    acknowledged_third_party_processing: bool = False


metric_store = Metrics()
cache = AuditCache()
limiter = RateLimiter(limit=int(os.getenv("LIVE_AUDIT_RATE_LIMIT", "10")), window_seconds=3600, redis_url=os.getenv("REDIS_URL"))
daily_budget = DailyBudget(max_calls=int(os.getenv("DAILY_LLM_CALL_CAP", "100")))
llm_client: LLMClient = LLMClient()
sessions: dict[str, AuditSession] = {}
SESSION_TTL_SECONDS = 900
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "1"))
cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if origin.strip()]
app = FastAPI(title="CareAudit API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def content_length_limit(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    length = request.headers.get("content-length")
    max_length = MAX_PDF_BYTES if request.url.path == "/extract-pdf" else 100_000
    if length and int(length) > max_length:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=413, content={"detail": "Request body is too large. Remove non-bill content and try again."})
    return await call_next(request)


@app.get("/health")
def health() -> dict[str, str]:
    """Return a deliberately PII-free health status."""
    return {"status": "ok", "service": "careaudit-api"}


@app.get("/metrics")
def metrics() -> dict[str, float | int]:
    """Placeholder for the public, PII-free metrics surface."""
    return metric_store.snapshot()


@app.post("/extract-pdf")
async def extract_pdf(file: UploadFile = File(...)) -> dict[str, object]:
    """Extract a synthetic/redacted itemized bill without persisting its PDF bytes."""
    contents = await file.read(MAX_PDF_BYTES + 1)
    started = time.monotonic()
    try:
        with stage_span("pdf_extraction"):
            redacted_text, bill = extract_pdf_bill(contents, file.content_type)
    except PDFExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    metric_store.observe_stage("pdf_extraction", (time.monotonic() - started) * 1000)
    return {
        "redacted_text": redacted_text,
        "bill": bill.model_dump(mode="json"),
        "storage": "in_memory_only",
        "needs_confirmation": True,
    }


@app.get("/prices")
def prices(
    code: str = Query(min_length=4, max_length=7, pattern=r"^[A-Za-z0-9]+$"),
    hospital: str | None = Query(default=None, max_length=160),
) -> dict[str, object]:
    try:
        records = search_published_prices(code, hospital)
    except Exception:
        raise HTTPException(status_code=503, detail="Published-price records are temporarily unavailable. Try again later.") from None
    return {"records": records}


def sse(event: str, payload: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


@app.post("/audits")
def create_audit(request: AuditRequest, http_request: Request) -> dict[str, object]:
    identity = client_ip(http_request, TRUST_PROXY_HEADERS, TRUSTED_PROXY_COUNT)
    if request.acknowledged_third_party_processing and not limiter.allow(identity):
        raise HTTPException(status_code=429, detail="Please wait before starting another audit.")
    started_extract = time.monotonic()
    try:
        with stage_span("pii_redaction"):
            bill = extract_bill(request.redacted_text)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    metric_store.observe_stage("pii_redaction", (time.monotonic() - started_extract) * 1000)
    audit_id = str(uuid4())
    sessions[audit_id] = AuditSession(
        bill=bill,
        expires_at=time.monotonic() + SESSION_TTL_SECONDS,
        acknowledged_third_party_processing=request.acknowledged_third_party_processing,
    )
    metric_store.audits_total += 1
    metric_store.stages_total += 1
    log_event("audit_created", audit_id=audit_id, source_hash=bill.source_hash, line_item_count=len(bill.line_items))
    return {
        "audit_id": audit_id,
        "stage": "awaiting_confirmation",
        "bill": bill.model_dump(mode="json"),
        "live_provider_requires_acknowledgement": True,
    }


@app.post("/audits/{audit_id}/confirm")
def confirm_audit(audit_id: str) -> StreamingResponse:
    session = sessions.get(audit_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Audit session not found.")
    if session.expired():
        sessions.pop(audit_id, None)
        raise HTTPException(status_code=410, detail="Audit session expired. Start a new redacted audit.")
    bill = session.bill

    def events() -> Iterator[str]:
        started = time.monotonic()
        last_stage = started
        key = f"{cache_key(bill)}:{'live' if session.acknowledged_third_party_processing else 'demo'}"
        cached = cache.get(key)
        with stage_span("extract", cache_backend=cache.backend):
            yield sse("extracting", {"stage": "extracting"})
        log_event("stage", audit_id=audit_id, stage="extracting", elapsed_ms=0)
        metric_store.observe_ttft((time.monotonic() - started) * 1000)
        if isinstance(cached, dict) and "findings" in cached and "draft" in cached:
            cache_status = "HIT"
            metric_store.cache_hits_total += 1
            findings_payload = cached["findings"]
            draft_text = cached["draft"]
            demo_reason = cached.get("demo_reason")
            yield sse("verifying", {"stage": "verifying"})
            yield sse("bundling", {"stage": "bundling"})
            yield sse("pricing", {"stage": "pricing"})
            if isinstance(findings_payload, list):
                for finding_item in findings_payload:
                    yield sse("finding", {"finding": finding_item})
            yield sse("drafting", {"stage": "drafting"})
            if demo_reason:
                yield sse("demo_mode", {"demo_mode": True, "reason": demo_reason})
            metric_store.stages_total += 5
            total_ms = (time.monotonic() - started) * 1000
            metric_store.observe_latency(total_ms)
            log_event("audit_complete", audit_id=audit_id, finding_count=len(findings_payload) if isinstance(findings_payload, list) else 0, demo_mode=demo_reason is not None, elapsed_ms=total_ms)
            yield sse("done", {
                "stage": "done",
                "findings": findings_payload,
                "draft": draft_text,
                "demo_mode": demo_reason is not None,
                "demo_reason": demo_reason,
                "telemetry": {"total_latency_ms": round(total_ms, 2), "ttft_ms": round(metric_store.ttft_ms[-1], 2) if metric_store.ttft_ms else 0.0, "retrieval_ms": 0.0, "cache_status": cache_status, "cache_backend": cache.backend, "token_count": metric_store.input_tokens_total + metric_store.output_tokens_total, "estimated_cost_usd": round(metric_store.cost_usd_total, 8)},
            })
            return

        yield sse("verifying", {"stage": "verifying"})
        log_event("stage", audit_id=audit_id, stage="verifying", elapsed_ms=0)
        with stage_span("retrieve", cache_backend=cache.backend):
            verified = verify_codes({"bill": bill, "confirmed": True, "known_codes": {item.code for item in bill.line_items}})
        verifying_ms = (time.monotonic() - last_stage) * 1000
        metric_store.observe_stage("verifying", verifying_ms)
        metric_store.observe_stage("retrieval", verifying_ms)
        last_stage = time.monotonic()
        yield sse("bundling", {"stage": "bundling"})
        yield sse("pricing", {"stage": "pricing"})
        log_event("stage", audit_id=audit_id, stage="pricing", elapsed_ms=0)
        with stage_span("ncci_check", cache_backend=cache.backend):
            audited = audit_rules({"bill": bill, **verified})
        with stage_span("price_compare", cache_backend=cache.backend):
            # Price references are deterministic public data in this workflow.
            pass
        for finding in audited["findings"]:
            yield sse("finding", {"finding": finding.model_dump(mode="json")})
        metric_store.observe_stage("auditing", (time.monotonic() - last_stage) * 1000)
        last_stage = time.monotonic()
        yield sse("drafting", {"stage": "drafting"})
        log_event("stage", audit_id=audit_id, stage="drafting", elapsed_ms=0)
        with stage_span("appeal_draft", cache_backend=cache.backend):
            complete = draft_appeal(audited)
        demo_reason = None
        if not session.acknowledged_third_party_processing:
            demo_reason = "Live AI was not used because third-party processing was not acknowledged."
        elif not daily_budget.allow():
            demo_reason = "Live AI quota is unavailable today; this is a canned demo audit."
        else:
            llm_started = time.monotonic()
            try:
                with stage_span("llm_inference", cache_backend=cache.backend):
                    live_response = llm_client.draft(normalized_prompt(bill))
                complete["draft"] = live_response.text
                metric_store.input_tokens_total += live_response.input_tokens
                metric_store.output_tokens_total += live_response.output_tokens
                metric_store.cost_usd_total += reference_cost_usd(live_response)
            except QuotaExceeded:
                demo_reason = "Live AI quota is unavailable; this is a canned demo audit."
            metric_store.observe_stage("llm_inference", (time.monotonic() - llm_started) * 1000)
        metric_store.observe_stage("drafting", (time.monotonic() - last_stage) * 1000)
        if demo_reason:
            yield sse("demo_mode", {"demo_mode": True, "reason": demo_reason})
        cache_status = "MISS"
        findings_payload = [item.model_dump(mode="json") for item in complete["findings"]]
        cache.put(key, {"findings": findings_payload, "draft": complete["draft"], "demo_reason": demo_reason})
        metric_store.stages_total += 5
        metric_store.observe_latency((time.monotonic() - started) * 1000)
        log_event("audit_complete", audit_id=audit_id, finding_count=len(complete["findings"]), demo_mode=demo_reason is not None, elapsed_ms=(time.monotonic() - started) * 1000)
        total_ms = (time.monotonic() - started) * 1000
        yield sse("done", {
            "stage": "done",
            "findings": findings_payload,
            "draft": complete["draft"],
            "demo_mode": demo_reason is not None,
            "demo_reason": demo_reason,
            "telemetry": {"total_latency_ms": round(total_ms, 2), "ttft_ms": round(metric_store.ttft_ms[-1], 2) if metric_store.ttft_ms else 0.0, "retrieval_ms": round(metric_store.stage_latencies_ms.get("verifying", [0])[-1], 2), "cache_status": cache_status, "cache_backend": cache.backend, "token_count": metric_store.input_tokens_total + metric_store.output_tokens_total, "estimated_cost_usd": round(metric_store.cost_usd_total, 8)},
        })

    return StreamingResponse(events(), media_type="text/event-stream")

