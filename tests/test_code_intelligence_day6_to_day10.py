import json

from fastapi.testclient import TestClient

from app.main import app
from app.services.code_intelligence import analyze_repository
from app.services.intelligence_report import report_as_json


def test_repository_inventory_and_languages(tmp_path):
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / "app.ts").write_text("const answer: number = 42;\n", encoding="utf-8")
    report = analyze_repository(tmp_path)
    assert report["summary"]["files_scanned"] == 2
    assert report["languages"]["Python"] == 1
    assert report["languages"]["TypeScript"] == 1
    assert report["summary"]["lines_of_code"] == 2


def test_python_ast_detects_dangerous_patterns(tmp_path):
    (tmp_path / "unsafe.py").write_text(
        "import pickle\n"
        "import subprocess\n"
        "value = eval(user_input)\n"
        "obj = pickle.load(file_obj)\n"
        "subprocess.run(command, shell=True)\n"
        "try:\n"
        "    work()\n"
        "except:\n"
        "    pass\n",
        encoding="utf-8",
    )
    report = analyze_repository(tmp_path)
    rules = {item["rule_id"] for item in report["findings"]}
    assert "python_eval" in rules
    assert "python_pickle_load" in rules
    assert "python_subprocess_shell_true" in rules
    assert "python_bare_except" in rules


def test_todo_and_possible_secret_rules(tmp_path):
    (tmp_path / "config.js").write_text(
        'const TODO = "FIXME";\nAPI_KEY = "abcdefghijk123456";\n',
        encoding="utf-8",
    )
    report = analyze_repository(tmp_path)
    rules = {item["rule_id"] for item in report["findings"]}
    assert "todo_marker" in rules
    assert "hardcoded_secret" in rules


def test_invalid_repository_path_is_rejected(tmp_path):
    missing = tmp_path / "does-not-exist"
    try:
        analyze_repository(missing)
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "existing directory" in str(exc)


def test_report_is_valid_json(tmp_path):
    (tmp_path / "hello.py").write_text("print('ok')\n", encoding="utf-8")
    report = analyze_repository(tmp_path)
    decoded = json.loads(report_as_json(report))
    assert decoded["schema_version"] == "1.0"
    assert decoded["execution_policy"].startswith("source inspection only")


def test_workspace_api_rejects_path_traversal():
    client = TestClient(app)
    response = client.post(
        "/api/v1/intelligence/analyze",
        json={"folder": ".."},
    )
    assert response.status_code == 422
