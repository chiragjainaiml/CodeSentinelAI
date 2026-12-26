from __future__ import annotations
import hashlib, json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _root(value: str | Path) -> Path:
    p = Path(value).expanduser().resolve()
    if not p.is_dir():
        raise ValueError("Repository directory does not exist.")
    return p

def _patch_dir(root: Path, patch_id: str) -> Path:
    if not patch_id or len(patch_id) != 32 or any(c not in "0123456789abcdef" for c in patch_id.lower()):
        raise ValueError("Invalid patch identifier.")
    base = (root / ".codesentinel" / "patches").resolve()
    target = (base / patch_id).resolve()
    if target.parent != base or not (target / "metadata.json").is_file():
        raise ValueError("Patch proposal not found.")
    return target

def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))

def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def _audit_path(root: Path) -> Path:
    return root / ".codesentinel" / "audit.jsonl"

def append_audit(root: Path, action: str, patch_id: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    path = _audit_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = "0" * 64
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
        if lines:
            previous = json.loads(lines[-1])["entry_hash"]
    entry = {"at": _now(), "action": action, "patch_id": patch_id, "details": details or {}, "previous_hash": previous}
    canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    entry["entry_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return entry

def verify_audit(root_value: str | Path) -> dict[str, Any]:
    root = _root(root_value)
    path = _audit_path(root)
    if not path.exists():
        return {"valid": True, "entries": 0, "head": "0" * 64}
    previous = "0" * 64
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        supplied = item.pop("entry_hash", None)
        if item.get("previous_hash") != previous:
            return {"valid": False, "entries": count, "reason": "previous_hash_mismatch"}
        canonical = json.dumps(item, sort_keys=True, separators=(",", ":"))
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if supplied != expected:
            return {"valid": False, "entries": count, "reason": "entry_hash_mismatch"}
        previous = supplied
        count += 1
    return {"valid": True, "entries": count, "head": previous}

def decide_patch(root_value: str | Path, patch_id: str, decision: str, reviewer: str, note: str = "") -> dict[str, Any]:
    root = _root(root_value)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")
    reviewer = reviewer.strip()
    if not reviewer or len(reviewer) > 120:
        raise ValueError("Reviewer is required (1-120 characters).")
    folder = _patch_dir(root, patch_id)
    metadata_path = folder / "metadata.json"
    metadata = _read_json(metadata_path)
    if metadata.get("status") != "pending_human_review":
        raise ValueError("Only pending proposals can be approved or rejected.")
    metadata["status"] = decision
    metadata["review"] = {"reviewer": reviewer, "note": note[:1000], "decided_at": _now()}
    _write_json(metadata_path, metadata)
    append_audit(root, decision, patch_id, {"reviewer": reviewer, "note": note[:300]})
    return metadata

def apply_patch(root_value: str | Path, patch_id: str, actor: str) -> dict[str, Any]:
    root = _root(root_value)
    actor = actor.strip()
    if not actor or len(actor) > 120:
        raise ValueError("Actor is required (1-120 characters).")
    folder = _patch_dir(root, patch_id)
    metadata_path = folder / "metadata.json"
    metadata = _read_json(metadata_path)
    if metadata.get("status") != "approved":
        raise ValueError("Patch must be explicitly approved before application.")
    if metadata.get("source_modified") is True:
        raise ValueError("Patch was already applied.")
    relative = metadata.get("file", "")
    target = (root / relative).resolve()
    if target == root or not target.is_relative_to(root) or not target.is_file() or target.is_symlink():
        raise ValueError("Unsafe or missing patch target.")
    expected_hash = metadata.get("original_sha256")
    candidate_rel = metadata.get("candidate_file")
    candidate = (root / candidate_rel).resolve() if candidate_rel else None
    if not expected_hash or candidate is None or not candidate.is_file() or not candidate.is_relative_to(root):
        raise ValueError("This proposal predates safe-apply metadata. Create a new proposal before applying.")
    current_hash = hashlib.sha256(target.read_bytes()).hexdigest()
    if current_hash != expected_hash:
        raise ValueError("Source file changed after proposal creation. Patch was not applied.")
    candidate_bytes = candidate.read_bytes()
    candidate_hash = hashlib.sha256(candidate_bytes).hexdigest()
    if candidate_hash != metadata.get("candidate_sha256"):
        raise ValueError("Staged candidate integrity check failed.")
    backup_dir = root / ".codesentinel" / "applied_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_file = backup_dir / f"{patch_id}.original"
    if backup_file.exists():
        raise ValueError("A backup already exists for this patch; refusing to overwrite.")
    backup_file.write_bytes(target.read_bytes())
    fd, temp_name = tempfile.mkstemp(prefix=target.name, suffix=".codesentinel.tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(candidate_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, target)
    except Exception:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    metadata["status"] = "applied"
    metadata["source_modified"] = True
    metadata["applied"] = {"actor": actor, "at": _now(), "backup_file": backup_file.relative_to(root).as_posix(), "applied_sha256": candidate_hash}
    _write_json(metadata_path, metadata)
    append_audit(root, "applied", patch_id, {"actor": actor, "file": relative, "backup": backup_file.relative_to(root).as_posix()})
    return {"status": "applied", "patch_id": patch_id, "file": relative, "backup_file": backup_file.relative_to(root).as_posix(), "source_modified": True}

def restore_patch(root_value: str | Path, patch_id: str, actor: str) -> dict[str, Any]:
    root = _root(root_value)
    folder = _patch_dir(root, patch_id)
    metadata_path = folder / "metadata.json"
    metadata = _read_json(metadata_path)
    if metadata.get("status") != "applied":
        raise ValueError("Only an applied patch can be restored.")
    relative = metadata.get("file", "")
    target = (root / relative).resolve()
    backup_rel = metadata.get("applied", {}).get("backup_file", "")
    backup = (root / backup_rel).resolve()
    if not target.is_file() or not target.is_relative_to(root) or not backup.is_file() or not backup.is_relative_to(root):
        raise ValueError("Target or backup is missing or unsafe.")
    expected = metadata.get("applied", {}).get("applied_sha256")
    if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise ValueError("Target changed after patch application; refusing automatic restore.")
    data = backup.read_bytes()
    # Atomic restore: write and fsync a temporary sibling, then replace the target.
    fd, temp_name = tempfile.mkstemp(prefix=target.name, suffix=".codesentinel.restore.tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, target)
    except Exception:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    metadata["status"] = "restored"
    metadata["restored"] = {"actor": actor[:120], "at": _now()}
    _write_json(metadata_path, metadata)
    append_audit(root, "restored", patch_id, {"actor": actor[:120], "file": relative})
    return {"status": "restored", "patch_id": patch_id, "file": relative}

def export_report(root_value: str | Path, job_id: str) -> dict[str, Any]:
    root = _root(root_value)
    if not job_id or len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id.lower()):
        raise ValueError("Invalid workflow job identifier.")
    job_path = (root / ".codesentinel" / "workflows" / f"{job_id}.json").resolve()
    expected = (root / ".codesentinel" / "workflows").resolve()
    if job_path.parent != expected or not job_path.is_file():
        raise ValueError("Workflow job not found.")
    job = _read_json(job_path)
    report = {
        "report_version": "1.0", "generated_at": _now(),
        "project": "CodeSentinel AI", "job": job,
        "audit_integrity": verify_audit(root),
        "disclaimer": "Static heuristic analysis is not a security certification."
    }
    out = root / ".codesentinel" / "reports" / f"{job_id}.json"
    _write_json(out, report)
    return {"status": "created", "report_file": out.relative_to(root).as_posix(), "job_id": job_id}
