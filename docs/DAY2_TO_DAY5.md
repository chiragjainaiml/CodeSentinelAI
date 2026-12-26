# CodeSentinel AI — Days 2 to 5

## Day 2 — Repository ingestion
- Public GitHub URL validation.
- ZIP archive download with a 25 MB cap.
- Safe ZIP member path checks and extraction limits.
- Skips common dependency/build directories.
- File inventory and language detection.

## Day 3 — Static analysis
- Rule-based source scanning for risky Python patterns.
- Findings include rule ID, severity, message, file, line and snippet.
- This is a starter static analyzer, not a complete SAST engine.

## Day 4 — Patch proposal
- Generates a unified diff for whitespace/final-newline cleanup.
- Never modifies repository files.
- Human approval remains mandatory.

## Day 5 — Test planning and orchestration
- Produces language-aware test command suggestions.
- Does not execute untrusted repository code on the host.
- Actual execution requires a properly isolated, resource-limited sandbox.
- Docker availability and sandbox hardening are separate future tasks.

## API
- POST `/api/v1/repositories/scan`
- JSON body: `{"repo_url":"https://github.com/owner/repository"}`

## Safety boundaries
- Only public GitHub HTTPS repository URLs are accepted.
- Download and extraction limits are enforced.
- Repository source files are read as data; they are not imported or executed.
- Patch application is disabled.
- Tests from submitted repositories are not run on the host.