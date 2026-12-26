from pathlib import Path
from typing import Any

from app.services.docker_sandbox import DockerSandboxRunner
from app.services.test_planner import build_test_plan


class TesterAgent:
    name = "TesterAgent"

    def plan(self, repository_path: str | Path) -> dict[str, Any]:
        return build_test_plan(repository_path)

    def run_python_tests(self, repository_path: str | Path, timeout_seconds: int = 60) -> dict[str, Any]:
        return DockerSandboxRunner().run_python_tests(repository_path, timeout_seconds)
