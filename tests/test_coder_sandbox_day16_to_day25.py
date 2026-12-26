import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.docker_sandbox import DockerSandboxRunner, SandboxUnavailable
from app.services.patch_engine import create_patch_proposal, get_patch_proposal
from app.services.test_planner import build_test_plan


def test_patch_proposal_creates_diff_and_candidate_without_changing_source(tmp_path):
    source = tmp_path / "app.py"
    source.write_text("value = 1\n", encoding="utf-8")
    result = create_patch_proposal(
        tmp_path, "app.py", "value = 1\n", "value = 2\n", "Correct the value."
    )
    assert result["status"] == "pending_human_review"
    assert result["source_modified"] is False
    assert "-value = 1" in result["diff"]
    assert "+value = 2" in result["diff"]
    assert source.read_text(encoding="utf-8") == "value = 1\n"
    assert (tmp_path / result["candidate_file"]).read_text(encoding="utf-8") == "value = 2\n"


def test_patch_rejects_stale_source(tmp_path):
    (tmp_path / "app.py").write_text("new value\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Source changed"):
        create_patch_proposal(tmp_path, "app.py", "old value\n", "patched\n", "Fix")


def test_patch_rejects_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="Path traversal"):
        create_patch_proposal(tmp_path, "../outside.py", "a", "b", "Fix")


def test_patch_metadata_can_be_retrieved(tmp_path):
    (tmp_path / "app.py").write_text("a\n", encoding="utf-8")
    proposal = create_patch_proposal(tmp_path, "app.py", "a\n", "b\n", "Change")
    loaded = get_patch_proposal(tmp_path, proposal["patch_id"])
    assert loaded["patch_id"] == proposal["patch_id"]
    assert loaded["status"] == "pending_human_review"


def test_test_plan_detects_python_tests(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_sample.py").write_text("def test_ok(): assert True\n")
    plan = build_test_plan(tmp_path)
    assert plan["execution_status"] == "planned_not_executed"
    assert plan["test_commands"][0]["language"] == "Python"


def test_test_plan_detects_package_json(tmp_path):
    (tmp_path / "package.json").write_text('{"scripts":{"test":"jest"}}')
    plan = build_test_plan(tmp_path)
    assert any(item["language"] == "JavaScript/TypeScript" for item in plan["test_commands"])


def test_docker_runner_rejects_bad_timeout(tmp_path):
    runner = DockerSandboxRunner(docker_executable="docker")
    with pytest.raises(ValueError, match="Timeout"):
        runner.run_python_tests(tmp_path, 999)


def test_docker_runner_uses_security_flags(tmp_path):
    runner = DockerSandboxRunner(docker_executable="docker")
    with patch("app.services.docker_sandbox.shutil.which", return_value="docker"), \
         patch("app.services.docker_sandbox.subprocess.run") as mocked:
        mocked.side_effect = [
            subprocess.CompletedProcess(["docker", "image", "inspect"], 0, "", ""),
            subprocess.CompletedProcess(["docker", "run"], 0, "2 passed", ""),
        ]
        result = runner.run_python_tests(tmp_path, 30)
    run_args = mocked.call_args_list[1].args[0]
    assert "--network" in run_args and "none" in run_args
    assert "--read-only" in run_args
    assert "--cap-drop" in run_args and "ALL" in run_args
    assert "--pids-limit" in run_args
    assert result["status"] == "passed"


def test_docker_runner_does_not_pull_missing_image(tmp_path):
    runner = DockerSandboxRunner(docker_executable="docker")
    with patch("app.services.docker_sandbox.shutil.which", return_value="docker"), \
         patch("app.services.docker_sandbox.subprocess.run") as mocked:
        mocked.return_value = subprocess.CompletedProcess(["docker", "image", "inspect"], 1, "", "missing")
        with pytest.raises(SandboxUnavailable, match="missing"):
            runner.run_python_tests(tmp_path)
    assert mocked.call_count == 1


def test_workspace_patch_api_rejects_traversal():
    client = TestClient(app)
    response = client.post("/api/v1/workspace/patch-proposals", json={
        "folder": "..",
        "file_path": "x.py",
        "expected_original": "a",
        "proposed_content": "b",
        "rationale": "Fix issue",
    })
    assert response.status_code == 422


def test_workspace_test_plan_api_rejects_missing_folder():
    client = TestClient(app)
    response = client.post(
        "/api/v1/workspace/test-plan",
        json={"folder": "folder_missing_for_test_123"}
    )
    assert response.status_code == 404
