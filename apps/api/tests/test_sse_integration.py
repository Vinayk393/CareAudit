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
    assert em_findings[0]["affected_line_numbers"] == [2, 3]
    assert names[-1] == "done"
    assert provider.prompts


def test_session_expiry_is_reported_over_http() -> None:
    client = TestClient(main.app)
    created = client.post("/audits", json={"redacted_text": "99214 1 $185.00 Office"})
    audit_id = created.json()["audit_id"]
    main.sessions[audit_id].expires_at = 0
    expired = client.post(f"/audits/{audit_id}/confirm")
    assert expired.status_code == 410
    assert "expired" in expired.json()["detail"]
