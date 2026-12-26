from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.coder_agent import CoderAgent
from app.agents.tester_agent import TesterAgent
from app.services.docker_sandbox import SandboxUnavailable
from app.services.patch_engine import get_patch_proposal

router = APIRouter(prefix="/api/v1/workspace", tags=["coder-and-tester"])
PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = (PROJECT_ROOT / "workspace").resolve()
coder = CoderAgent()
tester = TesterAgent()


def _workspace_folder(folder: str) -> Path:
    candidate = (WORKSPACE_ROOT / folder).resolve()
    if candidate.parent != WORKSPACE_ROOT or not candidate.is_dir():
        raise HTTPException(status_code=404, detail="Workspace repository folder not found.")
    return candidate


class PatchRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
    file_path: str = Field(min_length=1, max_length=240)
    expected_original: str = Field(max_length=100000)
    proposed_content: str = Field(max_length=100000)
    rationale: str = Field(min_length=3, max_length=1000)


class FolderRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class SandboxRequest(FolderRequest):
    timeout_seconds: int = Field(default=60, ge=1, le=120)


@router.post("/patch-proposals")
def create_patch(request: PatchRequest):
    root = _workspace_folder(request.folder)
    try:
        return coder.propose(
            root, request.file_path, request.expected_original,
            request.proposed_content, request.rationale
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{folder}/patch-proposals/{patch_id}")
def read_patch(folder: str, patch_id: str):
    root = _workspace_folder(folder)
    try:
        return get_patch_proposal(root, patch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/test-plan")
def test_plan(request: FolderRequest):
    root = _workspace_folder(request.folder)
    try:
        return tester.plan(root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/run-python-tests")
def run_python_tests(request: SandboxRequest):
    root = _workspace_folder(request.folder)
    try:
        return tester.run_python_tests(root, request.timeout_seconds)
    except SandboxUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
