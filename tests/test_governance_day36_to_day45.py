import hashlib
import json
from pathlib import Path
import pytest
from app.services.governance import decide_patch, apply_patch, restore_patch, verify_audit, export_report

def _proposal(root: Path):
    target = root / "sample.py"
    target.write_text("value = 1\n", encoding="utf-8")
    import uuid, difflib
    pid = uuid.uuid4().hex
    folder = root / ".codesentinel" / "patches" / pid
    (folder / "candidate").mkdir(parents=True)
    candidate = folder / "candidate" / "sample.py"
    candidate.write_text("value = 2\n", encoding="utf-8")
    (folder / "proposal.diff").write_text("diff\n", encoding="utf-8")
    meta = {
        "patch_id": pid, "file": "sample.py", "rationale": "test patch",
        "status": "pending_human_review", "source_modified": False,
        "candidate_file": candidate.relative_to(root).as_posix(),
        "original_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest()
    }
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    return pid, target

def test_approval_apply_and_restore_are_explicit_and_safe(tmp_path):
    pid, target = _proposal(tmp_path)
    with pytest.raises(ValueError):
        apply_patch(tmp_path, pid, "tester")
    decide_patch(tmp_path, pid, "approved", "human-reviewer", "looks good")
    result = apply_patch(tmp_path, pid, "operator")
    assert result["status"] == "applied"
    assert target.read_text(encoding="utf-8") == "value = 2\n"
    restored = restore_patch(tmp_path, pid, "operator")
    assert restored["status"] == "restored"
    assert target.read_text(encoding="utf-8") == "value = 1\n"
    assert verify_audit(tmp_path)["valid"] is True

def test_source_change_blocks_apply(tmp_path):
    pid, target = _proposal(tmp_path)
    decide_patch(tmp_path, pid, "approved", "reviewer")
    target.write_text("value = 99\n", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        apply_patch(tmp_path, pid, "operator")

def test_rejected_patch_cannot_apply(tmp_path):
    pid, _ = _proposal(tmp_path)
    decide_patch(tmp_path, pid, "rejected", "reviewer")
    with pytest.raises(ValueError):
        apply_patch(tmp_path, pid, "operator")

def test_audit_tampering_is_detected(tmp_path):
    pid, _ = _proposal(tmp_path)
    decide_patch(tmp_path, pid, "rejected", "reviewer")
    path = tmp_path / ".codesentinel" / "audit.jsonl"
    item = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    item["action"] = "tampered"
    path.write_text(json.dumps(item) + "\n", encoding="utf-8")
    assert verify_audit(tmp_path)["valid"] is False

def test_report_export_requires_existing_job(tmp_path):
    with pytest.raises(ValueError):
        export_report(tmp_path, "a" * 32)
