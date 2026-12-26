from pathlib import Path
from typing import Any

from app.services.code_intelligence import analyze_repository


class MultiLanguageAnalyzerAgent:
    """Deterministic, local-first analyzer. This is static analysis, not an LLM."""

    name = "MultiLanguageAnalyzerAgent"

    def analyze(self, repository_path: str | Path) -> dict[str, Any]:
        return analyze_repository(repository_path)
