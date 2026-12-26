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