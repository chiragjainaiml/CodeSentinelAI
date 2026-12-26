# CodeSentinel AI — Days 11–15

## Delivered in this milestone
- Day 11: Python function/class inventory and parameter metadata.
- Day 12: cross-file import relationship map (conservative approximation).
- Day 13: additional heuristic checks for mutable defaults, weak hashes,
  YAML unsafe loading, and disabled TLS verification.
- Day 14: consolidated deep-analysis report with architecture metadata,
  normalized findings, severity counts, and explicit limitations.
- Day 15: workspace-scoped deep-analysis API and automated tests.

## API
POST /api/v1/intelligence/deep-analyze
Body: {"folder": "repository-folder-name"}

The folder must be a direct child of the project's workspace directory.

## Safety
The analyzer reads source code as text and parses Python with ast.
It does not import, execute, install, or run code from the scanned repository.
Existing file count and byte limits are reused.

## Limitations
- Deterministic static analysis only; no LLM reasoning.
- Import graph is approximate and may not resolve every Python package layout.
- AST deep analysis is Python-only; other languages receive inventory and
  the baseline checks from Days 6–10.
- Heuristic findings can be false positives or false negatives.
- No Docker sandbox, patch application, GitHub PR creation, authentication,
  or production deployment is included.
