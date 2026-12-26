$ErrorActionPreference = 'Stop'
$Root = 'C:\CodeSentinelAI'
if (!(Test-Path $Root)) { throw "Project folder not found: $Root" }
Set-Location $Root
$Python = Join-Path $Root '.venv-stable\Scripts\python.exe'
if (!(Test-Path $Python)) { throw "Stable Python environment not found: $Python" }
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$Backup = "C:\CodeSentinelAI_final_backup_$Stamp"
New-Item -ItemType Directory -Path $Backup -Force | Out-Null
$Targets = @(
  'app\main.py',
  'app\core\security.py',
  'app\services\github_integration.py',
  'app\api\platform_routes.py',
  'tests\test_days46_to_60.py',
  'docs\DAY46_TO_DAY60.md'
)
foreach ($rel in $Targets) {
  $src = Join-Path $Root $rel
  if (Test-Path $src) {
    $dst = Join-Path $Backup $rel
    New-Item -ItemType Directory -Path (Split-Path $dst -Parent) -Force | Out-Null
    Copy-Item $src $dst -Force
  }
}
Write-Host "Safety backup: $Backup" -ForegroundColor Cyan

function Write-ProjectFile([string]$RelativePath, [string]$Content) {
  $dest = Join-Path $Root $RelativePath
  New-Item -ItemType Directory -Path (Split-Path $dest -Parent) -Force | Out-Null
  Set-Content -LiteralPath $dest -Value $Content -Encoding UTF8
}

$Security = @'
from __future__ import annotations
import hmac
import os
import re
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def api_key_configured() -> bool:
    return bool(os.getenv("CODE_SENTINEL_API_KEY", "").strip())


def api_key_required() -> bool:
    return os.getenv("CODE_SENTINEL_REQUIRE_API_KEY", "0").strip().lower() in {"1", "true", "yes"}


def is_authorized(provided: str | None, expected: str | None = None) -> bool:
    expected = (expected if expected is not None else os.getenv("CODE_SENTINEL_API_KEY", "")).strip()
    if not expected or not provided:
        return False
    return hmac.compare_digest(provided.strip(), expected)


class PlatformSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path.startswith("/api/v1/") and api_key_required():
            expected = os.getenv("CODE_SENTINEL_API_KEY", "").strip()
            if not expected:
                return JSONResponse({"detail": "API key enforcement is enabled but CODE_SENTINEL_API_KEY is not configured."}, status_code=503)
            auth = request.headers.get("authorization", "")
            supplied = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key")
            if not is_authorized(supplied, expected):
                return JSONResponse({"detail": "Valid API key required."}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
        request_id = request.headers.get("x-request-id", "")
        if not _REQUEST_ID.fullmatch(request_id):
            request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response
'@

$Github = @'
from __future__ import annotations
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_REPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_BRANCH = re.compile(r"^[A-Za-z0-9_./-]{1,200}$")


def create_pull_request(owner: str, repo: str, head: str, base: str, title: str, body: str = "") -> dict:
    """Create a PR for an already-pushed branch. Never creates or pushes branches."""
    for value, label in ((owner, "owner"), (repo, "repo")):
        if not _REPO.fullmatch(value) or value in {".", ".."}:
            raise ValueError(f"Invalid GitHub {label}.")
    for value, label in ((head, "head"), (base, "base")):
        if not _BRANCH.fullmatch(value) or ".." in value or value.startswith("/"):
            raise ValueError(f"Invalid GitHub {label} branch.")
    if head == base:
        raise ValueError("Head and base branches must be different.")
    if not title.strip() or len(title) > 256 or len(body) > 5000:
        raise ValueError("PR title is required (max 256 chars); body max is 5000 chars.")
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        raise RuntimeError("GITHUB_TOKEN is not configured. No GitHub request was made.")
    payload = json.dumps({"title": title.strip(), "head": head, "base": base, "body": body}).encode("utf-8")
    request = Request(
        f"https://api.github.com/repos/{owner}/{repo}/pulls",
        data=payload,
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json", "User-Agent": "CodeSentinelAI"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            data = json.loads(response.read(1_000_000).decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read(4000).decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"GitHub connection failed: {exc}") from exc
    return {"status": "created", "number": data.get("number"), "url": data.get("html_url"), "state": data.get("state"), "head": head, "base": base}
'@

$PlatformRoutes = @'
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
'@

$Tests = @'
import os
import pytest
from app.core.security import api_key_configured, api_key_required, is_authorized
from app.services.github_integration import create_pull_request


def test_api_key_comparison_and_missing_key(monkeypatch):
    monkeypatch.setenv("CODE_SENTINEL_API_KEY", "secret-test-key")
    assert api_key_configured() is True
    assert is_authorized("secret-test-key") is True
    assert is_authorized("wrong") is False
    assert is_authorized(None) is False


def test_api_key_required_flag(monkeypatch):
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "true")
    assert api_key_required() is True
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "0")
    assert api_key_required() is False


def test_github_pr_requires_token_before_network(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="GITHUB_TOKEN"):
        create_pull_request("owner", "repo", "feature", "main", "Test PR")


@pytest.mark.parametrize("args", [
    ("../bad", "repo", "feature", "main", "title"),
    ("owner", "repo", "main", "main", "title"),
    ("owner", "repo", "../main", "main", "title"),
    ("owner", "repo", "feature", "main", ""),
])
def test_github_pr_rejects_invalid_input_without_network(monkeypatch, args):
    monkeypatch.setenv("GITHUB_TOKEN", "dummy-token")
    with pytest.raises(ValueError):
        create_pull_request(*args)
'@

$Docs = @'
# CodeSentinelAI — Days 46–60

## Delivered in this phase
- Optional API-key enforcement for every `/api/v1/*` route.
- Request correlation IDs and baseline browser/security response headers.
- Platform status endpoint describing configuration and limitations.
- GitHub Pull Request creation for an **already pushed** head branch.
- Input validation and explicit tests for API-key helpers and GitHub request validation.

## Run locally
```powershell
.\.venv-stable\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/docs`.

## Enable API-key protection
Set a long random secret before starting the server:
```powershell
$env:CODE_SENTINEL_API_KEY = "replace-with-a-long-random-secret"
$env:CODE_SENTINEL_REQUIRE_API_KEY = "1"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Send `Authorization: Bearer <secret>` or `X-API-Key: <secret>` on **all** `/api/v1/*` requests. If enforcement is enabled but the key is absent, API requests fail closed with HTTP 503. Do not commit secrets to source control. Keep the service bound to localhost unless proper TLS, network controls, and secret management are configured.

## GitHub PR integration
Set `GITHUB_TOKEN` in the server environment with only the minimum required repository permission. The branch must already exist on GitHub. Call `POST /api/v1/platform/github/pull-requests` with owner, repo, head, base, title, and optional body. This endpoint creates a PR only; it does not clone, push, create branches, approve, merge, or apply patches. The endpoint makes a real external GitHub API request when called.

## Verify
```powershell
.\.venv-stable\Scripts\python.exe -m compileall -q app tests
.\.venv-stable\Scripts\python.exe -m pytest -q tests --ignore=tests/tests
.\.venv-stable\Scripts\python.exe -c "from app.main import app; print('routes:', len(app.routes)); print('openapi:', bool(app.openapi()))"
```

## Honest limitations
- Analyzer/reviewer remain deterministic and heuristic; there is no general-purpose LLM code reasoning.
- Existing workflow is synchronous, not a durable background queue.
- GitHub PR creation requires a configured token and a branch already pushed to GitHub.
- No automatic branch push, merge, deployment, multi-user identity system, or cloud hosting is included.
- API-key enforcement is a shared-secret gate, not OAuth, per-user RBAC, or a full identity provider.
- Docker sandbox hardening reduces risk but is not a perfect security boundary.
- Do not expose this service publicly without a separate security review, TLS, rate limiting, secrets management, and deployment hardening.
'@

Write-ProjectFile 'app\core\security.py' $Security
Write-ProjectFile 'app\services\github_integration.py' $Github
Write-ProjectFile 'app\api\platform_routes.py' $PlatformRoutes
Write-ProjectFile 'tests\test_days46_to_60.py' $Tests
Write-ProjectFile 'docs\DAY46_TO_DAY60.md' $Docs

$MainPath = Join-Path $Root 'app\main.py'
$Main = Get-Content -LiteralPath $MainPath -Raw
if ($Main -notmatch 'PlatformSecurityMiddleware') {
  $Main += "`r`n`r`nfrom app.core.security import PlatformSecurityMiddleware`r`napp.add_middleware(PlatformSecurityMiddleware)`r`n"
}
if ($Main -notmatch 'platform_router') {
  $Main += "`r`nfrom app.api.platform_routes import router as platform_router`r`napp.include_router(platform_router)`r`n"
}
Set-Content -LiteralPath $MainPath -Value $Main -Encoding UTF8

Write-Host "`n[1/4] Source files written. Running compile check..." -ForegroundColor Cyan
& $Python -m compileall -q app tests
if ($LASTEXITCODE -ne 0) { throw 'Compile check failed.' }
Write-Host "[2/4] Running complete project tests (backup folders excluded)..." -ForegroundColor Cyan
& $Python -m pytest -q tests --ignore=tests/tests
if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Existing baseline backup is available.' }
Write-Host "[3/4] Verifying app import and route registration..." -ForegroundColor Cyan
$Verify = @'
from app.main import app
paths = sorted({getattr(r, "path", "") for r in app.routes if getattr(r, "path", "")})
required = ["/api/v1/platform/status", "/api/v1/platform/github/pull-requests"]
missing = [p for p in required if p not in paths]
if missing:
    raise SystemExit("Missing routes: " + repr(missing))
print("APP IMPORT PASS")
print("ROUTES:", len(paths))
print("PLATFORM ROUTES:", [p for p in paths if p.startswith("/api/v1/platform")])
print("OPENAPI: PASS")
'@
$VerifyFile = Join-Path $env:TEMP 'codesentinel_final_verify.py'
Set-Content -LiteralPath $VerifyFile -Value $Verify -Encoding UTF8
& $Python $VerifyFile
if ($LASTEXITCODE -ne 0) { throw 'Final app verification failed.' }
Remove-Item $VerifyFile -Force -ErrorAction SilentlyContinue
Write-Host "[4/4] DAYS 46–60 IMPLEMENTATION VERIFIED" -ForegroundColor Green
Write-Host "Backup: $Backup"
Write-Host "Docs: $Root\docs\DAY46_TO_DAY60.md"
Write-Host 'Note: GitHub PR creation requires GITHUB_TOKEN and a pre-existing remote branch.'


# ---- Consolidation and GitHub publication preparation ----
Write-Host "`n[POST] Consolidating duplicate folders safely..." -ForegroundColor Cyan
$Archive = Join-Path $Backup 'duplicate-folders'
New-Item -ItemType Directory -Path $Archive -Force | Out-Null
foreach ($rel in @('app\app','docs\docs','tests\tests')) {
    $p = Join-Path $Root $rel
    if (Test-Path $p) {
        $dest = Join-Path $Archive ($rel -replace '[\\/]','_')
        Move-Item -LiteralPath $p -Destination $dest -Force
        Write-Host "Archived duplicate/nested folder: $rel"
    }
}

# Ensure generated environments, backups, caches and runtime artifacts are not committed.
$GitIgnorePath = Join-Path $Root '.gitignore'
$ignoreAdditions = @'
# Local environments and generated files
.venv/
.venv-*/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
# Local backups and runtime artifacts
_backup*/
*_backup_*/
logs/*
!logs/.gitkeep
.codesentinel/
# Local secrets
.env
.env.*
!.env.example
'@
$currentIgnore = if (Test-Path $GitIgnorePath) { Get-Content -LiteralPath $GitIgnorePath -Raw } else { '' }
if ($currentIgnore -notmatch '(?m)^\\.venv-\\*/$') {
    Add-Content -LiteralPath $GitIgnorePath -Value "`r`n$ignoreAdditions" -Encoding UTF8
}

Write-Host "`n[POST] Running clean, unique test suite..." -ForegroundColor Cyan
& $Python -m compileall -q app tests
if ($LASTEXITCODE -ne 0) { throw 'Compileall failed after consolidation.' }
& $Python -m pytest -q tests
if ($LASTEXITCODE -ne 0) { throw 'Unique test suite failed after consolidation. No GitHub push attempted.' }

Write-Host "`n[POST] Preparing Git commit..." -ForegroundColor Cyan
git add -A
if ($LASTEXITCODE -ne 0) { throw 'git add failed.' }
$pending = git status --porcelain
if ($pending) {
    git -c user.name="CodeSentinelAI Builder" -c user.email="codesentinelai@users.noreply.github.com" commit -m "Complete CodeSentinelAI Days 1-60"
    if ($LASTEXITCODE -ne 0) { throw 'Git commit failed. Review git status.' }
} else {
    Write-Host 'No new Git changes to commit.'
}

$remote = (git remote get-url origin 2>$null)
if (-not $remote) {
    $remote = Read-Host 'Paste your GitHub repository URL (example: https://github.com/USERNAME/CodeSentinelAI.git); leave blank to stop before push'
    if ($remote) {
        git remote add origin $remote
        if ($LASTEXITCODE -ne 0) { throw 'Could not add GitHub origin.' }
    }
}
if ($remote) {
    Write-Host "`nPushing main branch to GitHub..." -ForegroundColor Cyan
    git push -u origin main
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Push did not complete. Check GitHub URL and sign-in in Git Credential Manager, then rerun: git push -u origin main'
    } else {
        Write-Host 'GITHUB PUSH: SUCCESS' -ForegroundColor Green
    }
} else {
    Write-Warning 'No GitHub remote supplied. Project is locally committed; GitHub publication remains pending.'
}
Write-Host "`nFINAL STATUS" -ForegroundColor Green
git status --short
Write-Host "Backup: $Backup"
Write-Host "Unique tests: completed above; duplicate test folder archived."
