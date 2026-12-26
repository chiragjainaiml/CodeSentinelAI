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