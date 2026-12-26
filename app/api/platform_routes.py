from __future__ import annotations
import os
import platform
import sys
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.core.security import api_key_configured, api_key_required
from app.services.github_integration import create_pull_request

router = APIRouter(prefix="/api/v1/platform", tags=["platform-operations"])

@router.get("/status")
def platform_status():
    return {
        "status": "ok",
        "service": "CodeSentinelAI",
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "api_key_required": api_key_required(),
        "api_key_configured": api_key_configured(),
        "github_integration_configured": bool(os.getenv("GITHUB_TOKEN", "").strip()),
        "github_pr_mode": "creates_pull_request_for_existing_remote_branch_only",
        "limitations": ["Static/heuristic analysis is not a security certification.", "GitHub integration does not create or push branches.", "Workflow execution is synchronous."]
    }

class PullRequestRequest(BaseModel):
    owner: str = Field(min_length=1, max_length=100)
    repo: str = Field(min_length=1, max_length=100)
    head: str = Field(min_length=1, max_length=200)
    base: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=256)
    body: str = Field(default="", max_length=5000)

@router.post("/github/pull-requests")
def github_pull_request(request: PullRequestRequest):
    try:
        return create_pull_request(request.owner, request.repo, request.head, request.base, request.title, request.body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        message = str(exc)
        code = 503 if "not configured" in message else 502
        raise HTTPException(status_code=code, detail=message) from exc
