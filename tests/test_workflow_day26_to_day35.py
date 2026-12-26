import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.workflow_engine import run_workflow, get_job, list_jobs

def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "sample_repo"
    repo.mkdir()
    (repo / "main.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_main.py").write_text(
        "from main import add\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8"
    )
    return repo

def test_workflow_runs_without_executing_repository(tmp_path):
    repo = make_repo(tmp_path)
    result = run_workflow(repo)
    assert result["status"] == "completed"
    assert result["source_modified"] is False
    assert result["approval_required"] is True
    assert result["summary"]["agents_completed"] == 3
    assert result["results"]["review"]["checks"]["no_source_execution"] is True
    assert get_job(repo, result["job_id"])["job_id"] == result["job_id"]
    assert len(list_jobs(repo)) == 1
    assert (repo / "main.py").read_text(encoding="utf-8").startswith("def add")

def test_job_id_validation_and_missing_job(tmp_path):
    repo = make_repo(tmp_path)
    try:
        get_job(repo, "../bad")
        assert False, "expected invalid identifier"
    except ValueError:
        pass
    try:
        get_job(repo, "a" * 32)
        assert False, "expected missing job"
    except ValueError:
        pass

def test_workflow_api_rejects_unknown_workspace():
    client = TestClient(app)
    response = client.post("/api/v1/workflows/run", json={"folder": "does-not-exist"})
    assert response.status_code == 404

def test_dashboard_route_is_available():
    client = TestClient(app)
    response = client.get("/api/v1/workflows/dashboard")
    assert response.status_code == 200
    assert "CodeSentinel AI" in response.text

def test_job_listing_limit_validation():
    client = TestClient(app)
    response = client.get("/api/v1/workflows/sample/jobs?limit=1000")
    assert response.status_code == 422