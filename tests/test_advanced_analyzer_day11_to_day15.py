import json

from fastapi.testclient import TestClient

from app.main import app
from app.services.advanced_analysis import deep_analyze_repository


def test_extracts_functions_classes_and_imports(tmp_path):
    (tmp_path / "models.py").write_text(
        "import os\n\nclass User:\n    pass\n\ndef create_user(name, active=True):\n    return name\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    assert report["architecture"]["definition_count"] == 2
    assert report["architecture"]["import_count"] == 1
    names = {item["name"] for item in report["architecture"]["definitions"]}
    assert {"User", "create_user"} <= names


def test_detects_mutable_default_argument(tmp_path):
    (tmp_path / "defaults.py").write_text(
        "def add_item(item, items=[]):\n    items.append(item)\n    return items\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    assert "python_mutable_default" in {item["rule_id"] for item in report["findings"]}


def test_detects_weak_hash_and_tls_verification_disabled(tmp_path):
    (tmp_path / "crypto.py").write_text(
        "import hashlib\nimport requests\n"
        "digest = hashlib.md5(data)\n"
        "response = requests.get(url, verify=False)\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    rules = {item["rule_id"] for item in report["findings"]}
    assert "python_weak_hash" in rules
    assert "python_tls_verify_disabled" in rules


def test_detects_yaml_load_without_safe_loader(tmp_path):
    (tmp_path / "config.py").write_text(
        "import yaml\nconfig = yaml.load(stream)\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    assert "python_yaml_unsafe_load" in {item["rule_id"] for item in report["findings"]}


def test_safe_yaml_loader_not_flagged(tmp_path):
    (tmp_path / "config.py").write_text(
        "import yaml\nconfig = yaml.load(stream, Loader=yaml.SafeLoader)\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    assert "python_yaml_unsafe_load" not in {item["rule_id"] for item in report["findings"]}


def test_report_contains_limits_and_does_not_execute_code(tmp_path):
    marker = tmp_path / "should_not_exist.txt"
    (tmp_path / "payload.py").write_text(
        f"from pathlib import Path\nPath(r'{marker}').write_text('executed')\n",
        encoding="utf-8",
    )
    report = deep_analyze_repository(tmp_path)
    assert report["schema_version"] == "1.1"
    assert "limitations" in report
    assert report["execution_policy"].startswith("source inspection only")
    assert not marker.exists()
    json.dumps(report)


def test_deep_analyze_api_rejects_traversal():
    client = TestClient(app)
    response = client.post(
        "/api/v1/intelligence/deep-analyze",
        json={"folder": ".."},
    )
    assert response.status_code == 422


def test_deep_analyze_api_rejects_unknown_workspace_folder():
    client = TestClient(app)
    response = client.post(
        "/api/v1/intelligence/deep-analyze",
        json={"folder": "folder_that_does_not_exist_123"},
    )
    assert response.status_code == 404
