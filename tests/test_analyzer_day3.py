from app.agents.analyzer import StaticAnalyzer
from app.core.pipeline_models import RepositoryInfo


def test_analyzer_detects_eval_and_todo(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("value = eval(user_input)\n# TODO: fix this\n", encoding="utf-8")
    repo = RepositoryInfo(
        repository_url="local://test",
        local_path=str(tmp_path),
        file_count=1,
        languages={"Python": 1},
        files=["sample.py"],
    )
    report = StaticAnalyzer().analyze(repo)
    rule_ids = {item.rule_id for item in report.findings}
    assert "PY001" in rule_ids
    assert "PY007" in rule_ids
    assert report.scanned_files == 1


def test_analyzer_ignores_clean_file(tmp_path):
    (tmp_path / "clean.py").write_text("value = 10\nprint(value)\n", encoding="utf-8")
    repo = RepositoryInfo("local://test", str(tmp_path), 1, {"Python": 1}, ["clean.py"])
    report = StaticAnalyzer().analyze(repo)
    assert report.findings == []