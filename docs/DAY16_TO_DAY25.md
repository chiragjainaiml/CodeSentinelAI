# CodeSentinel AI — Days 16–25

## Days 16–20: Coder Agent foundation
- Safe patch proposal engine.
- Unified diff generation.
- Stale-source detection.
- Candidate file stored under `.codesentinel/patches/<id>/candidate/`.
- Patch metadata and retrieval endpoint.
- Original repository file is never overwritten by this milestone.

## Days 21–25: Tester and sandbox foundation
- Language-aware test plan generation.
- Docker runner for a fixed Python pytest command.
- Docker flags: no network, read-only container root, read-only source bind,
  dropped capabilities, no-new-privileges, non-root user, memory/CPU/PID limits,
  bounded timeout, temporary writable filesystem.
- The runner requires a locally built `codesentinel-python-runner:latest` image.
- It never pulls an image automatically.
- Docker tests in the unit suite mock the Docker CLI. Actual Docker execution
  must be separately verified on the user's machine.

## Build the Python runner image
From the project root, after Docker Desktop is installed and running:

    docker build --pull -t codesentinel-python-runner:latest -f sandbox_images/python/Dockerfile sandbox_images/python

This build downloads the base image and installs pytest; it requires internet access
during image build. The test container itself runs with networking disabled.

## API endpoints
- POST /api/v1/workspace/patch-proposals
- GET  /api/v1/workspace/{folder}/patch-proposals/{patch_id}
- POST /api/v1/workspace/test-plan
- POST /api/v1/workspace/run-python-tests

## Patch proposal request
{
  "folder": "sample-repo",
  "file_path": "src/example.py",
  "expected_original": "old content",
  "proposed_content": "new content",
  "rationale": "Explain the change"
}

## Sandbox request
{
  "folder": "sample-repo",
  "timeout_seconds": 60
}

## Safety and limitations
- Patch generation is deterministic proposal/staging, not LLM-based code generation.
- Original source files are not modified and there is no automatic approval route.
- Docker is defense-in-depth, not a perfect security boundary; never run hostile
  repositories on a machine containing secrets or sensitive data.
- Only Python pytest execution is wired to the sandbox runner in this milestone.
- JavaScript, Java and Rust commands are planning metadata only; their runner images
  and execution adapters are not included.
- No LangGraph orchestration, GitHub PR creation, authentication, or production
  deployment is included.
