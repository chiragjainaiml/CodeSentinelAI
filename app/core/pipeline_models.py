from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RepositoryInfo:
    repository_url: str
    local_path: str
    file_count: int
    languages: dict[str, int]
    files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Finding:
    rule_id: str
    severity: str
    message: str
    file_path: str
    line: int
    snippet: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisReport:
    repository: RepositoryInfo
    findings: list[Finding]
    scanned_files: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository": self.repository.to_dict(),
            "findings": [item.to_dict() for item in self.findings],
            "scanned_files": self.scanned_files,
            "summary": {
                "total_findings": len(self.findings),
                "critical": sum(x.severity == "critical" for x in self.findings),
                "high": sum(x.severity == "high" for x in self.findings),
                "medium": sum(x.severity == "medium" for x in self.findings),
                "low": sum(x.severity == "low" for x in self.findings),
            },
        }