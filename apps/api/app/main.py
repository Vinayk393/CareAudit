"""Minimal Phase 0 health surface; audit endpoints arrive in later phases."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
    return {"audits_total": 0, "cache_hits_total": 0}

