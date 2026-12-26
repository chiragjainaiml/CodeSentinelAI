from __future__ import annotations

import re
from pathlib import Path

from app.core.pipeline_models import AnalysisReport, Finding, RepositoryInfo


RULES = [
    ("PY001", "high", re.compile(r"\beval\s*\("), "Use of eval() can execute arbitrary code."),
    ("PY002", "high", re.compile(r"\bexec\s*\("), "Use of exec() can execute arbitrary code."),
    ("PY003", "high", re.compile(r"\bpickle\.loads?\s*\("), "Untrusted pickle data can execute code during deserialization."),
    ("PY004", "medium", re.compile(r"\bsubprocess\.(?:run|Popen|call|check_output)\s*\([^)]*shell\s*=\s*True"), "subprocess with shell=True can introduce command injection."),
    ("PY005", "medium", re.compile(r"\bexcept\s*:\s*$"), "Bare except catches every exception and can hide failures."),
    ("PY006", "low", re.compile(r"\bpassword\s*=\s*['\"][^'\"]{4,}['\"]", re.IGNORECASE), "Possible hard-coded password; verify whether this is a real secret."),
    ("PY007", "low", re.compile(r"\bTODO\b|\bFIXME\b"), "Unresolved TODO/FIXME marker."),
]

TEXT_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".c", ".h", ".cpp", ".cs", ".go", ".rs", ".php", ".rb", ".kt", ".swift"}


class StaticAnalyzer:
    def analyze(self, repository: RepositoryInfo) -> AnalysisReport:
        root = Path(repository.local_path)
        findings: list[Finding] = []
        scanned = 0
        for relative in repository.files:
            path = root / relative
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            scanned += 1
            for line_number, line in enumerate(content.splitlines(), start=1):
                for rule_id, severity, pattern, message in RULES:
                    if pattern.search(line):
                        findings.append(Finding(
                            rule_id=rule_id,
                            severity=severity,
                            message=message,
                            file_path=relative,
                            line=line_number,
                            snippet=line.strip()[:240],
                        ))
        return AnalysisReport(repository=repository, findings=findings, scanned_files=scanned)