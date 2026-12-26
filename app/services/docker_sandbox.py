from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


class SandboxUnavailable(RuntimeError):
    pass


class DockerSandboxRunner:
    """Runs only the fixed Python pytest command in a constrained Docker container."""

    IMAGE = "codesentinel-python-runner:latest"
    MAX_TIMEOUT_SECONDS = 120

    def __init__(self, docker_executable: str | None = None):
        self.docker = docker_executable or shutil.which("docker") or "docker"

    def _docker_available(self) -> bool:
        return shutil.which(self.docker) is not None

    def run_python_tests(self, repository_path: str | Path, timeout_seconds: int = 60) -> dict[str, Any]:
        root = Path(repository_path).expanduser().resolve()
        if not root.is_dir():
            raise ValueError("Repository path must be an existing directory.")
        if timeout_seconds < 1 or timeout_seconds > self.MAX_TIMEOUT_SECONDS:
            raise ValueError("Timeout must be between 1 and 120 seconds.")
        if not self._docker_available():
            raise SandboxUnavailable("Docker CLI is not installed or not available on PATH.")

        inspect = subprocess.run(
            [self.docker, "image", "inspect", self.IMAGE],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if inspect.returncode != 0:
            raise SandboxUnavailable(
                f"Required local image {self.IMAGE} is missing. Build it using docs/Docker instructions; no image was pulled."
            )

        command = [
            self.docker, "run", "--rm", "--pull=never",
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true",
            "--memory", "384m",
            "--cpus", "0.50",
            "--pids-limit", "64",
            "--user", "65534:65534",
            "--mount", "type=tmpfs,destination=/tmp,tmpfs-size=134217728,tmpfs-mode=1777",
            "--mount", f"type=bind,src={root},dst=/src,readonly",
            "--workdir", "/tmp",
            "--env", "HOME=/tmp",
            self.IMAGE,
            "sh", "-lc",
            "mkdir -p /tmp/work && cp -R /src/. /tmp/work/ && python -m pytest -q -p no:cacheprovider",
        ]

        try:
            result = subprocess.run(
                command, capture_output=True, text=True,
                timeout=timeout_seconds, check=False,
            )
            return {
                "status": "passed" if result.returncode == 0 else "failed",
                "return_code": result.returncode,
                "stdout": result.stdout[-12000:],
                "stderr": result.stderr[-12000:],
                "sandbox": {
                    "network": "disabled",
                    "source_mount": "read-only",
                    "container_root_filesystem": "read-only",
                    "user": "65534:65534",
                    "memory_limit": "384m",
                    "cpu_limit": "0.50",
                    "pids_limit": 64,
                    "image": self.IMAGE,
                },
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "status": "timeout",
                "return_code": None,
                "stdout": (exc.stdout or "")[-12000:] if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "")[-12000:] if isinstance(exc.stderr, str) else "",
                "sandbox": {"image": self.IMAGE, "timeout_seconds": timeout_seconds},
            }
