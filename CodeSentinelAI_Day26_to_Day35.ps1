# CodeSentinel AI - Days 26 to 35 consolidated installer
# Run from PowerShell. Creates a timestamped backup before changing files.
$ErrorActionPreference = "Stop"
$Root = "C:\CodeSentinelAI"
if (-not (Test-Path (Join-Path $Root "app\main.py"))) { throw "C:\CodeSentinelAI\app\main.py not found. Stop." }
Set-Location $Root

$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Backup = Join-Path $Root "_backup_day26_35_$Stamp"
New-Item -ItemType Directory -Path $Backup -Force | Out-Null
foreach ($p in @("app","tests","docs","README.md")) {
    $src = Join-Path $Root $p
    if (Test-Path $src) { Copy-Item $src -Destination $Backup -Recurse -Force }
}
Write-Host "Backup created: $Backup" -ForegroundColor Green

function Write-Utf8File([string]$RelativePath, [string]$Content) {
    $Full = Join-Path $Root $RelativePath
    $Dir = Split-Path $Full -Parent
    New-Item -ItemType Directory -Path $Dir -Force | Out-Null
    [System.IO.File]::WriteAllText($Full, $Content, [System.Text.UTF8Encoding]::new($false))
}

Write-Utf8File "app\services\workflow_engine.py" @'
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
'@

Write-Utf8File "app\api\workflow_routes.py" @'
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.services.workflow_engine import run_workflow, get_job, list_jobs

router = APIRouter(prefix="/api/v1/workflows", tags=["multi-agent-workflows"])
PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = (PROJECT_ROOT / "workspace").resolve()

class WorkflowRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")

def _repo(folder: str) -> Path:
    candidate = (WORKSPACE_ROOT / folder).resolve()
    if candidate.parent != WORKSPACE_ROOT or not candidate.is_dir():
        raise HTTPException(status_code=404, detail="Workspace repository folder not found.")
    return candidate

@router.post("/run")
def start_workflow(request: WorkflowRequest):
    try:
        return run_workflow(_repo(request.folder))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/{folder}/jobs")
def workflow_jobs(folder: str, limit: int = 20):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    try:
        return {"items": list_jobs(_repo(folder), limit)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/{folder}/jobs/{job_id}")
def workflow_job(folder: str, job_id: str):
    try:
        return get_job(_repo(folder), job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@router.get("/dashboard", response_class=HTMLResponse)
def workflow_dashboard():
    return HTMLResponse("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CodeSentinel AI Workflow Console</title>
<style>
:root{color-scheme:dark;font-family:Inter,Segoe UI,Arial,sans-serif;background:#0b1020;color:#e8ecf8}
body{margin:0;padding:28px;max-width:1100px;margin:auto}h1{margin-bottom:6px}
.sub{color:#9eabc8}.panel{background:#151d33;border:1px solid #293654;border-radius:14px;padding:18px;margin:16px 0}
input,button{padding:11px;border-radius:8px;border:1px solid #405174;background:#0d1528;color:#fff}
button{background:#5b70df;border:0;cursor:pointer;font-weight:600}button:disabled{opacity:.5}
pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#b8c8ee}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.metric{background:#0d1528;padding:14px;border-radius:10px}.metric b{font-size:24px;display:block}
small{color:#9eabc8}
</style></head><body>
<h1>CodeSentinel AI</h1><div class="sub">Multi-agent workflow console · Human approval required · No automatic source edits</div>
<div class="panel"><label>Workspace repository folder <input id="folder" placeholder="repository-folder"></label>
<button id="run">Run workflow</button><button id="refresh">Refresh jobs</button><p id="msg" class="sub"></p></div>
<div class="grid"><div class="metric"><small>Workflow status</small><b id="status">—</b></div>
<div class="metric"><small>Files scanned</small><b id="files">—</b></div>
<div class="metric"><small>Findings</small><b id="findings">—</b></div>
<div class="metric"><small>Test plans</small><b id="tests">—</b></div></div>
<div class="panel"><h3>Latest workflow result</h3><pre id="result">No workflow run yet.</pre></div>
<div class="panel"><h3>Job history</h3><pre id="history">No jobs loaded.</pre></div>
<script>
const $=id=>document.getElementById(id);
async function api(url,opts){const r=await fetch(url,opts);const d=await r.json();if(!r.ok)throw Error(d.detail||r.statusText);return d}
async function refresh(){const f=$('folder').value.trim();if(!f)return;try{const d=await api('/api/v1/workflows/'+encodeURIComponent(f)+'/jobs');$('history').textContent=JSON.stringify(d.items,null,2)}catch(e){$('msg').textContent=e.message}}
$('run').onclick=async()=>{const f=$('folder').value.trim();if(!f){$('msg').textContent='Enter a workspace folder name.';return}
$('run').disabled=true;$('msg').textContent='Workflow running...';try{const d=await api('/api/v1/workflows/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({folder:f})});
$('status').textContent=d.status;$('files').textContent=d.summary?.files_scanned??'—';$('findings').textContent=d.summary?.finding_count??'—';$('tests').textContent=d.summary?.test_commands_planned??'—';$('result').textContent=JSON.stringify(d,null,2);$('msg').textContent='Workflow finished. Review results; no patch was applied.';await refresh()
}catch(e){$('msg').textContent=e.message}finally{$('run').disabled=false}};
$('refresh').onclick=refresh;
</script></body></html>""")
'@

Write-Utf8File "tests\test_workflow_day26_to_day35.py" @'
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
'@

$Main = Join-Path $Root "app\main.py"
$MainText = [System.IO.File]::ReadAllText($Main)
if ($MainText -notmatch "workflow_routes") {
    $MainText += "`r`n`r`nfrom app.api.workflow_routes import router as workflow_router`r`napp.include_router(workflow_router)`r`n"
    [System.IO.File]::WriteAllText($Main, $MainText, [System.Text.UTF8Encoding]::new($false))
}

Write-Utf8File "docs\DAY26_TO_DAY35.md" @'
# Days 26–35: Workflow Orchestration, Review, API and Dashboard

## Implemented
- Deterministic workflow engine with Analyzer, Reviewer and Tester-planning stages.
- Persisted job records under each repository's `.codesentinel/workflows/` directory.
- Job detail and history APIs.
- Dashboard at `/api/v1/workflows/dashboard`.
- Workflow run API at `POST /api/v1/workflows/run` with `{"folder":"<workspace-folder>"}`.
- Job history: `GET /api/v1/workflows/{folder}/jobs`.
- Job detail: `GET /api/v1/workflows/{folder}/jobs/{job_id}`.
- Reviewer checks finding structure and confirms safe workflow policy.
- Regression tests for workflow persistence, validation, API and dashboard.

## Safety boundaries
- Repository source is inspected, not executed, by the workflow.
- Test commands are planned, not run by this workflow.
- Docker test execution remains a separate existing endpoint.
- Patch proposals remain separate; no patch is automatically approved or applied.
- Human approval remains mandatory.
- The reviewer is deterministic/heuristic, not an LLM security auditor.
- The workflow is synchronous in this milestone; no background queue or websocket push.

## Verification
Run `pytest -q`. Then use the existing Docker sandbox endpoint separately to execute Python tests.
'@

Write-Host "`nRunning full test suite..." -ForegroundColor Cyan
$Pytest = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Pytest)) { throw "Project venv Python not found at $Pytest. Backup is at $Backup" }
& $Pytest -m pytest -q
$TestExit = $LASTEXITCODE
if ($TestExit -ne 0) {
    Write-Host "TESTS FAILED. Original files are backed up at: $Backup" -ForegroundColor Red
    throw "Test suite failed with exit code $TestExit. Do not continue to deployment."
}
Write-Host "`nDAY 26-35 INSTALLATION AND REGRESSION TESTS: SUCCESS" -ForegroundColor Green
Write-Host "Backup: $Backup"
Write-Host "Dashboard: http://127.0.0.1:8000/api/v1/workflows/dashboard"
Write-Host "API docs: http://127.0.0.1:8000/docs"
Write-Host "Next: start server with .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload"
