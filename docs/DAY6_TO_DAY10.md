# CodeSentinel AI — Days 6–10

## Delivered
- Day 6: source inventory, language identification, bounded file reading.
- Day 7: Python AST checks and deterministic multi-language pattern rules.
- Day 8: normalized findings, severity counts, risk score and JSON report.
- Day 9: workspace-scoped API endpoint at POST /api/v1/intelligence/analyze.
- Day 10: automated tests for inventory, detection, JSON output and path validation.

## API
POST /api/v1/intelligence/analyze
Body: {"folder": "repository-folder-name"}

The folder must be a direct child of the project's workspace directory.

## Safety boundary
This implementation reads source files as text. It does not import, execute, install,
or run tests from an untrusted repository. File count and byte limits are enforced.
The workspace API accepts only a simple folder name, not an arbitrary filesystem path.

## Current limitations
- Rules are deterministic static checks, not semantic AI reasoning.
- Language support means inventory and shared pattern checks; Python has AST checks.
- No Docker sandbox, LLM agent, patch application, GitHub PR creation, authentication,
  or production deployment is included in this milestone.
- Risk score is a heuristic triage indicator, not a security certification.
