from pathlib import Path
from typing import Any

from app.services.advanced_analysis import deep_analyze_repository


class AdvancedAnalyzerAgent:
    """Cross-file Python structure and heuristic security analyzer."""

    name = "AdvancedAnalyzerAgent"

    def analyze(self, repository_path: str | Path) -> dict[str, Any]:
        return deep_analyze_repository(repository_path)
