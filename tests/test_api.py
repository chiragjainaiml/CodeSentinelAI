from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["project"] == "CodeSentinel AI"


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_system_endpoint():
    response = client.get("/api/v1/system")
    data = response.json()

    assert response.status_code == 200
    assert data["agent_roles"] == [
        "analyzer", "coder", "tester"
    ]
    assert data["implemented_agents"] == []


def test_version():
    response = client.get("/")
    assert response.json()["version"] == "0.1.0"
