from fastapi.testclient import TestClient

from app.main import app


def test_health_is_pii_free() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "careaudit-api"}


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

