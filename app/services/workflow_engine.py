from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services.advanced_analysis import deep_analyze_repository
from app.services.test_planner import build_test_plan

_LOCK = threading.RLock()
_STATES = {"queued", "running", "completed", "failed", "cancelled"}

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _store(root: Path) -> Path:
    folder = root / ".codesentinel" / "workflows"
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def _safe_job_id(value: str) -> bool:
    return bool(value) and len(value) <= 40 and all(c in "0123456789abcdef-" for c in value.lower())

def _write_job(root: Path, job: dict[str, Any]) -> None:
    folder = _store(root)
    target = folder / f"{job['job_id']}.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(job, indent=2), encoding="utf-8")
    temp.replace(target)

def get_job(repository_root: str | Path, job_id: str) -> dict[str, Any]:
    root = Path(repository_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Repository path must be an existing directory.")
    if not _safe_job_id(job_id):
        raise ValueError("Invalid workflow job identifier.")
    target = (_store(root) / f"{job_id}.json").resolve()
    if target.parent != _store(root).resolve() or not target.is_file():
        raise ValueError("Workflow job not found.")
    return json.loads(target.read_text(encoding="utf-8"))

def list_jobs(repository_root: str | Path, limit: int = 20) -> list[dict[str, Any]]:
    root = Path(repository_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Repository path must be an existing directory.")
    limit = max(1, min(int(limit), 100))
    items = []
    for path in sorted(_store(root).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append({k: data.get(k) for k in ("job_id", "status", "created_at", "updated_at", "current_stage", "summary", "error")})
        except (OSError, ValueError):
            continue
    return items

def run_workflow(repository_root: str | Path) -> dict[str, Any]:
    """Synchronous, deterministic workflow. Never executes source or applies patches."""
    root = Path(repository_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Repository path must be an existing directory.")
    job = {
        "job_id": uuid.uuid4().hex,
        "status": "queued",
        "created_at": _now(),
        "updated_at": _now(),
        "current_stage": "queued",
        "events": [],
        "agents": {},
        "results": {},
        "summary": {},
        "approval_required": True,
        "source_modified": False,
        "error": None,
    }
    with _LOCK:
        _write_job(root, job)
        try:
            job["status"] = "running"
            stages = [
                ("analyzer", "static_analysis"),
                ("reviewer", "quality_review"),
                ("tester", "test_planning"),
            ]
            for agent, stage in stages:
                job["current_stage"] = stage
                job["updated_at"] = _now()
                job["events"].append({"stage": stage, "agent": agent, "status": "started", "at": _now()})
                _write_job(root, job)

                if agent == "analyzer":
                    analysis = deep_analyze_repository(root)
                    job["results"]["analysis"] = analysis
                    job["agents"][agent] = {"status": "completed", "finding_count": analysis.get("summary", {}).get("finding_count", 0)}
                elif agent == "reviewer":
                    findings = job["results"].get("analysis", {}).get("findings", [])
                    counts = {}
                    for item in findings:
                        severity = str(item.get("severity", "unknown"))
                        counts[severity] = counts.get(severity, 0) + 1
                    job["results"]["review"] = {
                        "status": "completed",
                        "checks": {
                            "analysis_present": True,
                            "findings_have_file": all(bool(x.get("file")) for x in findings),
                            "findings_have_rule": all(bool(x.get("rule_id")) for x in findings),
                            "no_source_execution": True,
                            "no_patch_auto_apply": True,
                        },
                        "severity_counts": counts,
                        "limitations": ["Heuristic review only; not an AI code review or security certification."]
                    }
                    job["agents"][agent] = {"status": "completed", "checks_passed": sum(job["results"]["review"]["checks"].values())}
                else:
                    plan = build_test_plan(root)
                    job["results"]["test_plan"] = plan
                    job["agents"][agent] = {"status": "completed", "execution_status": "planned_not_executed"}
                job["events"].append({"stage": stage, "agent": agent, "status": "completed", "at": _now()})
                job["updated_at"] = _now()
                _write_job(root, job)

            analysis = job["results"]["analysis"]
            job["summary"] = {
                "files_scanned": analysis.get("summary", {}).get("files_scanned", 0),
                "finding_count": analysis.get("summary", {}).get("finding_count", 0),
                "test_commands_planned": len(job["results"]["test_plan"].get("test_commands", [])),
                "agents_completed": len(job["agents"]),
            }
            job["status"] = "completed"
            job["current_stage"] = "completed"
            job["events"].append({"stage": "workflow", "status": "completed", "at": _now()})
        except Exception as exc:
            job["status"] = "failed"
            job["current_stage"] = "failed"
            job["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"
            job["events"].append({"stage": "workflow", "status": "failed", "at": _now()})
        finally:
            job["updated_at"] = _now()
            _write_job(root, job)
    return job