from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.multilang_analyzer import MultiLanguageAnalyzerAgent

router = APIRouter(prefix="/api/v1/intelligence", tags=["intelligence"])
PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = (PROJECT_ROOT / "workspace").resolve()
analyzer = MultiLanguageAnalyzerAgent()


class AnalyzeWorkspaceRequest(BaseModel):
    folder: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


@router.post("/analyze")
def analyze_workspace(request: AnalyzeWorkspaceRequest):
    # Only a direct child folder of workspace is accepted; no arbitrary filesystem paths.
    candidate = (WORKSPACE_ROOT / request.folder).resolve()
    if candidate.parent != WORKSPACE_ROOT or not candidate.is_dir():
        raise HTTPException(status_code=404, detail="Workspace repository folder not found.")
    try:
        return analyzer.analyze(candidate)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
