# Release hardening status

This change set applies two verified code-level hardenings:
1. API-key enforcement is mandatory when `APP_ENV=production`; a missing key causes protected API requests to fail closed with HTTP 503.
2. Patch restore writes to a temporary file in the target directory, flushes it, and atomically replaces the target.

## Required production environment
- `APP_ENV=production`
- `CODE_SENTINEL_API_KEY` set to a long, random secret in the deployment secret store.
- Do not commit secrets or expose the service directly to the public internet without TLS, network restrictions, rate limiting, and an identity/RBAC layer.

## Important security boundary
The API key is a shared bearer secret, not user authentication. Reviewer and actor names in request bodies are assertions, not verified identities. This release does NOT implement per-user accounts, RBAC, independent reviewer identity, externally anchored audit logs, database-backed jobs, or a production deployment platform. Do not treat the current approval workflow as a regulated or tamper-proof control.

## Verification
Run `python -m compileall -q app tests` and `python -m pytest -q`.
GitHub Actions CI is added for Python 3.11 and 3.12. A green local run does not mean the remote workflow has run; confirm the Actions result on GitHub.
