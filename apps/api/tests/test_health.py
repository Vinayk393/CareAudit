from fastapi.testclient import TestClient

from app.main import app


def test_health_is_pii_free() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "careaudit-api"}


def test_cors_allows_configured_local_origin() -> None:
    response = TestClient(app).options(
        "/audits",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_audit_creation_returns_confirmation_boundary() -> None:
    response = TestClient(app).post("/audits", json={"redacted_text": "01/01/2026\n99214 1 $185.00 Office"})
    assert response.status_code == 200
    assert response.json()["stage"] == "awaiting_confirmation"
    assert "audit_id" in response.json()


def test_expired_audit_returns_gone(monkeypatch: object) -> None:
    from app.main import sessions
    from app.runtime import AuditSession

    response = TestClient(app).post("/audits", json={"redacted_text": "99214 1 $185.00 Office"})
    audit_id = response.json()["audit_id"]
    sessions[audit_id] = AuditSession(bill=sessions[audit_id].bill, expires_at=0)
    assert TestClient(app).post(f"/audits/{audit_id}/confirm").status_code == 410


def test_content_length_limit_returns_413() -> None:
    response = TestClient(app).post("/audits", content="x", headers={"content-length": "100001", "content-type": "application/json"})
    assert response.status_code == 413


def test_unparseable_bill_returns_actionable_422() -> None:
    response = TestClient(app).post("/audits", json={"redacted_text": "this is not an itemized billing line"})
    assert response.status_code == 422
    assert "edit the parsed items manually" in response.json()["detail"]


def test_price_lookup_returns_cited_public_records(monkeypatch) -> None:
    from app import main

    monkeypatch.setattr(main, "search_published_prices", lambda code, hospital: ({
        "code": code, "hospital": hospital or "Example Hospital", "cash": "125.00",
        "gross": "310.00", "negotiated": None, "source_file": "prices.csv", "source_row": 12,
    },))
    response = TestClient(main.app).get("/prices?code=99214&hospital=Example")
    assert response.status_code == 200
    assert response.json()["records"][0]["source_row"] == 12


def test_price_lookup_reports_database_outage(monkeypatch) -> None:
    from app import main

    def unavailable(code: str, hospital: str | None) -> tuple[()]:
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(main, "search_published_prices", unavailable)
    response = TestClient(main.app).get("/prices?code=99214")
    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]


def test_live_provider_is_not_called_without_processing_acknowledgement(monkeypatch) -> None:
    from app.llm import MockLLMClient
    from app import main

    fake_provider = MockLLMClient()
    monkeypatch.setattr(main, "llm_client", fake_provider)
    client = TestClient(app)
    created = client.post("/audits", json={"redacted_text": "99214 1 $185.00 Office"})
    stream = client.post(f"/audits/{created.json()['audit_id']}/confirm")
    assert stream.status_code == 200
    assert fake_provider.prompts == []
    assert "third-party processing was not acknowledged" in stream.text


def test_live_prompt_excludes_synthetic_pii(monkeypatch) -> None:
    from app import main
    from app.llm import MockLLMClient
    from app.runtime import DailyBudget

    fake_provider = MockLLMClient()
    monkeypatch.setattr(main, "llm_client", fake_provider)
    monkeypatch.setattr(main, "daily_budget", DailyBudget(max_calls=5))
    pii = "fake.patient@example.test 415-555-0199 123-45-6789 123456789"
    client = TestClient(app)
    created = client.post(
        "/audits",
        json={"redacted_text": f"99214 1 $185.00 Office {pii}", "acknowledged_third_party_processing": True},
    )
    response = client.post(f"/audits/{created.json()['audit_id']}/confirm")
    assert response.status_code == 200
    assert len(fake_provider.prompts) == 1
    assert pii not in fake_provider.prompts[0]
    assert "fake.patient" not in fake_provider.prompts[0]


def test_logs_and_metrics_exclude_synthetic_bill_text(caplog) -> None:
    secret_bill_text = "SYNTHETIC-BILL-TEXT-DO-NOT-LOG"
    client = TestClient(app)
    created = client.post("/audits", json={"redacted_text": f"99214 1 $185.00 {secret_bill_text}"})
    response = client.post(f"/audits/{created.json()['audit_id']}/confirm")
    assert response.status_code == 200
    assert secret_bill_text not in caplog.text
    assert secret_bill_text not in client.get("/metrics").text

