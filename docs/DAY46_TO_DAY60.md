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
