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

