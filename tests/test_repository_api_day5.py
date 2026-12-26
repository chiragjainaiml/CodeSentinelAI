from fastapi.testclient import TestClient

from app.main import app


def test_repository_scan_rejects_invalid_url_without_network():
    client = TestClient(app)
    response = client.post(
        "/api/v1/repositories/scan",
        json={"repo_url": "https://example.com/not-github"},
    )
    assert response.status_code == 400
    assert "GitHub" in response.json()["detail"]