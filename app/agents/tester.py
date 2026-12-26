from __future__ import annotations

from pathlib import Path


class SafeTestRunner:
    """Plans tests but never executes untrusted repository code on the host."""

    def create_test_plan(self, repository_path: str | Path, languages: dict[str, int]) -> dict:
        path = Path(repository_path).resolve()
        commands: list[str] = []
        if "Python" in languages:
            commands.append("python -m pytest -q")
        if "JavaScript" in languages or "TypeScript" in languages:
            commands.append("npm test")
        if "Java" in languages:
            commands.append("mvn test")
        if not commands:
            commands.append("Manual test discovery required")

        return {
            "repository_path": str(path),
            "suggested_commands": commands,
            "execution_status": "blocked_pending_isolated_sandbox",
            "executed": False,
            "reason": (
                "Repository code and test configuration are untrusted. "
                "Execution is disabled until a resource-limited isolated sandbox is configured."
            ),
        }

    def run(self, repository_path: str | Path) -> dict:
        return self.create_test_plan(repository_path, {})