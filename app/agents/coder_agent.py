from pathlib import Path
from typing import Any

from app.services.patch_engine import create_patch_proposal


class CoderAgent:
    """Safe patch proposal agent; this milestone does not autonomously edit source."""

    name = "CoderAgent"

    def propose(
        self,
        repository_path: str | Path,
        file_path: str,
        expected_original: str,
        proposed_content: str,
        rationale: str,
    ) -> dict[str, Any]:
        return create_patch_proposal(
            repository_path, file_path, expected_original, proposed_content, rationale
        )
