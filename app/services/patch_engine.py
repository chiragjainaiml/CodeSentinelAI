from __future__ import annotations
import difflib
import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

def _safe_source_file(root: Path, relative_path: str) -> Path:
    if not relative_path or Path(relative_path).is_absolute():
        raise ValueError("A relative source file path is required.")
    base = root.expanduser().resolve()
    target = (base / relative_path).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Path traversal is not allowed.")
    if target == base or not target.is_file() or target.is_symlink():
        raise ValueError("Source file does not exist or is unsafe.")
    if target.stat().st_size > 1_000_000:
        raise ValueError("Patch target exceeds 1 MB.")
    return target

def create_patch_proposal(repository_root: str | Path, relative_path: str,
                          expected_original: str, proposed_content: str,
                          rationale: str) -> dict[str, Any]:
    root = Path(repository_root).expanduser().resolve()
    target = _safe_source_file(root, relative_path)
    current = target.read_text(encoding="utf-8", errors="replace")
    if current != expected_original:
        raise ValueError("Source changed since analysis.")
    if len(proposed_content.encode("utf-8")) > 1_000_000:
        raise ValueError("Proposed content exceeds 1 MB.")
    if not rationale.strip():
        raise ValueError("A non-empty patch rationale is required.")

    patch_id = uuid.uuid4().hex
    patch_root = root / ".codesentinel" / "patches" / patch_id
    patch_root.mkdir(parents=True, exist_ok=False)

    diff = "".join(difflib.unified_diff(
        current.splitlines(keepends=True),
        proposed_content.splitlines(keepends=True),
        fromfile=f"a/{relative_path}",
        tofile=f"b/{relative_path}",
    ))

    staged_file = patch_root / "candidate" / relative_path
    staged_file.parent.mkdir(parents=True, exist_ok=True)
    staged_file.write_text(proposed_content, encoding="utf-8")

    metadata = {
        "patch_id": patch_id,
        "file": relative_path.replace("\\", "/"),
        "rationale": rationale.strip(),
        "status": "pending_human_review",
        "source_modified": False,
        "diff_file": "proposal.diff",
        "candidate_file": str(staged_file.relative_to(root)).replace("\\", "/"),
        "original_sha256": hashlib.sha256(current.encode("utf-8")).hexdigest(),
        "candidate_sha256": hashlib.sha256(proposed_content.encode("utf-8")).hexdigest(),
    }
    (patch_root / "proposal.diff").write_text(diff, encoding="utf-8")
    (patch_root / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return {**metadata, "diff": diff}

def get_patch_proposal(repository_root: str | Path, patch_id: str) -> dict[str, Any]:
    if not patch_id or len(patch_id) != 32 or any(
        ch not in "0123456789abcdef" for ch in patch_id.lower()
    ):
        raise ValueError("Invalid patch identifier.")
    root = Path(repository_root).expanduser().resolve()
    patch_root = (root / ".codesentinel" / "patches" / patch_id).resolve()
    expected_parent = (root / ".codesentinel" / "patches").resolve()
    if patch_root.parent != expected_parent:
        raise ValueError("Invalid patch location.")
    metadata_path = patch_root / "metadata.json"
    diff_path = patch_root / "proposal.diff"
    if not metadata_path.is_file() or not diff_path.is_file():
        raise ValueError("Patch proposal not found.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["diff"] = diff_path.read_text(encoding="utf-8")
    return metadata
