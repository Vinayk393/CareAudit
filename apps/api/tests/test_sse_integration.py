import json

from fastapi.testclient import TestClient

from app import main
from app.llm import MockLLMClient
from app.runtime import DailyBudget


def _events(body: str) -> list[tuple[str, dict[str, object]]]:
    chunks = [chunk for chunk in body.split("\n\n") if chunk]
    return [(chunk.splitlines()[0].removeprefix("event: "), json.loads(chunk.splitlines()[1].removeprefix("data: "))) for chunk in chunks]


def test_confirm_streams_stages_findings_and_citations_in_order(monkeypatch) -> None:
    provider = MockLLMClient()
    monkeypatch.setattr(main, "llm_client", provider)
    monkeypatch.setattr(main, "daily_budget", DailyBudget(max_calls=10))
    client = TestClient(main.app)
    created = client.post(
        "/audits",
        json={"redacted_text": "01/01/2023\n99214 1 $185.00 Office\n99214 1 $185.00 Office", "acknowledged_third_party_processing": True},
    )
    response = client.post(f"/audits/{created.json()['audit_id']}/confirm")
    events = _events(response.text)
    names = [name for name, _ in events]
    assert ["extracting", "verifying", "bundling", "pricing", "drafting"] == [name for name in names if name in {"extracting", "verifying", "bundling", "pricing", "drafting"}]
    findings = [payload["finding"] for name, payload in events if name == "finding"]
    assert findings and all(finding["citations"] for finding in findings)
    em_findings = [finding for finding in findings if finding["finding_type"] == "em_level_question"]
    assert len(em_findings) == 1
    assert em_findings[0]["affected_line_numbers"] == [1, 2]
    assert names[-1] == "done"
    assert provider.prompts
    telemetry = events[-1][1]["telemetry"]
    assert set(telemetry) == {"total_latency_ms", "ttft_ms", "retrieval_ms", "cache_status", "cache_backend", "token_count", "estimated_cost_usd"}
    assert "Office" not in json.dumps(telemetry)


def test_confirm_short_circuits_on_cache_hit(monkeypatch) -> None:
    from app.runtime import AuditCache

    provider = MockLLMClient()
    monkeypatch.setattr(main, "llm_client", provider)
    monkeypatch.setattr(main, "daily_budget", DailyBudget(max_calls=10))
    monkeypatch.setattr(main, "cache", AuditCache(redis_url=None))
    client = TestClient(main.app)
    payload = {"redacted_text": "02/14/2026\n99285 1 $2450.00 ER\n99285 1 $2450.00 ER", "acknowledged_third_party_processing": True}
    first_id = client.post("/audits", json=payload).json()["audit_id"]
    first_events = _events(client.post(f"/audits/{first_id}/confirm").text)
    assert first_events[-1][1]["telemetry"]["cache_status"] == "MISS"
    assert len(provider.prompts) == 1

    second_id = client.post("/audits", json=payload).json()["audit_id"]
    second_events = _events(client.post(f"/audits/{second_id}/confirm").text)
    assert second_events[-1][1]["telemetry"]["cache_status"] == "HIT"
    assert len(provider.prompts) == 1


def test_session_expiry_is_reported_over_http() -> None:
    client = TestClient(main.app)
    created = client.post("/audits", json={"redacted_text": "99214 1 $185.00 Office"})
    audit_id = created.json()["audit_id"]
    main.sessions[audit_id].expires_at = 0
    expired = client.post(f"/audits/{audit_id}/confirm")
    assert expired.status_code == 410
    assert "expired" in expired.json()["detail"]
