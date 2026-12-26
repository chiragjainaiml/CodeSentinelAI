from __future__ import annotations

from app.agents.analyzer import StaticAnalyzer
from app.agents.tester import SafeTestRunner
from app.core.pipeline_models import RepositoryInfo


class CodeSentinelPipeline:
    def __init__(self):
        self.analyzer = StaticAnalyzer()
        self.tester = SafeTestRunner()

    def inspect(self, repository: RepositoryInfo) -> dict:
        report = self.analyzer.analyze(repository)
        test_plan = self.tester.create_test_plan(repository.local_path, repository.languages)
        return {
            "analysis": report.to_dict(),
            "test_plan": test_plan,
            "patch_policy": {
                "automatic_application": False,
                "approval_required": True,
                "message": "Patch proposals require human review and approval.",
            },
        }