from __future__ import annotations

import difflib
from pathlib import Path


class PatchProposalAgent:
    """Creates reviewable, non-applied formatting-only patch proposals."""

    def propose_formatting_patch(self, file_path: str | Path) -> dict:
        path = Path(file_path)
        original = path.read_text(encoding="utf-8")
        lines = original.splitlines(keepends=True)
        cleaned = [line.rstrip(" \t\r\n") + "\n" for line in lines]
        proposed = "".join(cleaned)
        if proposed and not proposed.endswith("\n"):
            proposed += "\n"
        diff = "".join(difflib.unified_diff(
            original.splitlines(keepends=True),
            proposed.splitlines(keepends=True),
            fromfile=f"a/{path.name}",
            tofile=f"b/{path.name}",
        ))
        return {
            "file": str(path),
            "changed": original != proposed,
            "diff": diff,
            "applied": False,
            "note": "Proposal only. No repository file was modified.",
        }