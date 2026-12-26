from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.orchestrator import CodeSentinelPipeline
from app.services.repository_ingestion import RepositoryIngestionError, RepositoryIngestionService


router = APIRouter(prefix="/api/v1/repositories", tags=["repositories"])


class RepositoryScanRequest(BaseModel):
    repo_url: str = Field(min_length=10, max_length=300)


@router.post("/scan")
def scan_repository(request: RepositoryScanRequest):
    try:
        repository = RepositoryIngestionService().ingest_github(request.repo_url)
        result = CodeSentinelPipeline().inspect(repository)
        return {
            "status": "completed",
            "repository": repository.to_dict(),
            **result,
        }
    except RepositoryIngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc