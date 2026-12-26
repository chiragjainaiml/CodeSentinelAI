from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services.governance import decide_patch, apply_patch, restore_patch, verify_audit, export_report

router = APIRouter(prefix="/api/v1/governance", tags=["approval-and-governance"])
PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = (PROJECT_ROOT / "workspace").resolve()

def _repo(folder: str) -> Path:
    if not folder or len(folder) > 120 or not folder[0].isalnum() or any(not (c.isalnum() or c in "_.-") for c in folder):
        raise HTTPException(status_code=422, detail="Invalid workspace folder name.")
    root = (WORKSPACE_ROOT / folder).resolve()
    if root.parent != WORKSPACE_ROOT or not root.is_dir():
        raise HTTPException(status_code=404, detail="Workspace repository folder not found.")
    return root

class DecisionRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120)
    reviewer: str = Field(min_length=1, max_length=120)
    decision: str
    note: str = Field(default="", max_length=1000)

class ApplyRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120)
    actor: str = Field(min_length=1, max_length=120)

class ReportRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120)
    job_id: str = Field(min_length=32, max_length=32)

@router.post("/patches/{patch_id}/decision")
def patch_decision(patch_id: str, request: DecisionRequest):
    try:
        return decide_patch(_repo(request.folder), patch_id, request.decision, request.reviewer, request.note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/patches/{patch_id}/apply")
def patch_apply(patch_id: str, request: ApplyRequest):
    try:
        return apply_patch(_repo(request.folder), patch_id, request.actor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/patches/{patch_id}/restore")
def patch_restore(patch_id: str, request: ApplyRequest):
    try:
        return restore_patch(_repo(request.folder), patch_id, request.actor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/{folder}/audit/verify")
def audit_verify(folder: str):
    try:
        return verify_audit(_repo(folder))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/reports/export")
def report_export(request: ReportRequest):
    try:
        return export_report(_repo(request.folder), request.job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
