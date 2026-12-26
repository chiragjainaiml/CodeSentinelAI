from app.agents.coder import PatchProposalAgent
from app.agents.tester import SafeTestRunner


def test_patch_agent_proposes_but_does_not_apply(tmp_path):
    file = tmp_path / "sample.py"
    original = "x = 1   \n"
    file.write_text(original, encoding="utf-8")
    result = PatchProposalAgent().propose_formatting_patch(file)
    assert result["changed"] is True
    assert result["applied"] is False
    assert file.read_text(encoding="utf-8") == original
    assert "-x = 1" in result["diff"]


def test_safe_test_runner_never_executes_untrusted_code(tmp_path):
    result = SafeTestRunner().create_test_plan(tmp_path, {"Python": 2})
    assert result["executed"] is False
    assert result["execution_status"] == "blocked_pending_isolated_sandbox"
    assert "python -m pytest -q" in result["suggested_commands"]