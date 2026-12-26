from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

MAX_FILES = 2000
MAX_FILE_BYTES = 1_000_000
MAX_TOTAL_BYTES = 20_000_000

LANGUAGES = {
    ".py": "Python", ".pyw": "Python",
    ".js": "JavaScript", ".jsx": "JavaScript",
    ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript",
    ".java": "Java", ".c": "C", ".h": "C/C++",
    ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".hpp": "C++", ".hh": "C++",
    ".go": "Go", ".rs": "Rust",
}

IGNORED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", "dist", "build", ".next",
    "target", "coverage",
}

RULES = [
    ("hardcoded_secret", "high", re.compile(
        r"(?i)\b(api[_-]?key|secret|password|token)\b\s*[:=]\s*['\"][^'\"]{8,}['\"]"
    ), "Possible hardcoded credential."),
    ("eval_usage", "high", re.compile(r"\beval\s*\("),
     "Dynamic eval() usage can execute untrusted input."),
    ("exec_usage", "high", re.compile(r"\bexec\s*\("),
     "Dynamic exec() usage can execute arbitrary code."),
    ("shell_true", "high", re.compile(r"shell\s*=\s*True"),
     " subprocess shell=True can create command-injection risk."),
    ("todo_marker", "info", re.compile(r"\b(TODO|FIXME|XXX)\b"),
     "Unresolved TODO/FIXME marker."),
]

SEVERITY_WEIGHT = {"critical": 25, "high": 12, "medium": 6, "low": 2, "info": 0}


def _finding(rule: str, severity: str, message: str, path: str,
             line: int | None, snippet: str = "") -> dict[str, Any]:
    return {
        "rule_id": rule,
        "severity": severity,
        "message": message.strip(),
        "file": path,
        "line": line,
        "snippet": snippet[:240],
    }


def _python_ast_findings(source: str, relative_path: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [_finding(
            "python_syntax_error", "medium",
            f"Python syntax could not be parsed: {exc.msg}",
            relative_path, exc.lineno, ""
        )]

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = ""
            if isinstance(node.func, ast.Name):
                name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                name = node.func.attr

            if name in {"eval", "exec"}:
                findings.append(_finding(
                    f"python_{name}", "high",
                    f"Use of {name}() requires careful input validation.",
                    relative_path, getattr(node, "lineno", None), name
                ))

            if name == "load" and isinstance(node.func, ast.Attribute):
                owner = node.func.value
                if isinstance(owner, ast.Name) and owner.id == "pickle":
                    findings.append(_finding(
                        "python_pickle_load", "high",
                        "pickle.load() can execute code while deserializing untrusted data.",
                        relative_path, getattr(node, "lineno", None), "pickle.load"
                    ))

            if name in {"run", "Popen", "call"}:
                for keyword in node.keywords:
                    if keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                        findings.append(_finding(
                            "python_subprocess_shell_true", "high",
                            "subprocess shell=True may expose command-injection risk.",
                            relative_path, getattr(node, "lineno", None), "shell=True"
                        ))

        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(_finding(
                "python_bare_except", "low",
                "Bare except catches every exception; prefer specific exception types.",
                relative_path, getattr(node, "lineno", None), "except:"
            ))

    return findings


def analyze_repository(root: str | Path) -> dict[str, Any]:
    """Read source files only. Never imports or executes repository code."""
    base = Path(root).expanduser().resolve()
    if not base.exists() or not base.is_dir():
        raise ValueError("Repository path must be an existing directory.")

    findings: list[dict[str, Any]] = []
    language_counts: dict[str, int] = {}
    files_scanned = 0
    total_bytes = 0
    lines_of_code = 0
    truncated = False

    for path in base.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            language = LANGUAGES.get(path.suffix.lower())
            if not language:
                continue
            if files_scanned >= MAX_FILES:
                truncated = True
                break
            size = path.stat().st_size
            if size > MAX_FILE_BYTES or total_bytes + size > MAX_TOTAL_BYTES:
                truncated = True
                continue

            raw = path.read_bytes()
            source = raw.decode("utf-8", errors="replace")
            relative = path.relative_to(base).as_posix()
            files_scanned += 1
            total_bytes += len(raw)
            language_counts[language] = language_counts.get(language, 0) + 1
            lines_of_code += sum(1 for line in source.splitlines() if line.strip())

            if language == "Python":
                findings.extend(_python_ast_findings(source, relative))

            for line_number, line in enumerate(source.splitlines(), start=1):
                for rule_id, severity, pattern, message in RULES:
                    if pattern.search(line):
                        findings.append(_finding(
                            rule_id, severity, message, relative, line_number, line.strip()
                        ))
        except (OSError, ValueError):
            continue

    # Deduplicate identical rule/file/line findings.
    unique: dict[tuple[str, str, int | None], dict[str, Any]] = {}
    for item in findings:
        key = (item["rule_id"], item["file"], item["line"])
        unique[key] = item
    findings = sorted(
        unique.values(),
        key=lambda item: (
            {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(item["severity"], 5),
            item["file"], item["line"] or 0
        )
    )

    score = min(100, sum(SEVERITY_WEIGHT.get(item["severity"], 0) for item in findings))
    counts = {level: sum(1 for item in findings if item["severity"] == level)
              for level in ("critical", "high", "medium", "low", "info")}

    return {
        "schema_version": "1.0",
        "repository": base.name,
        "summary": {
            "files_scanned": files_scanned,
            "lines_of_code": lines_of_code,
            "bytes_read": total_bytes,
            "finding_count": len(findings),
            "severity_counts": counts,
            "risk_score": score,
            "risk_level": "high" if score >= 40 else "medium" if score >= 15 else "low",
            "truncated": truncated,
        },
        "languages": dict(sorted(language_counts.items())),
        "findings": findings,
        "execution_policy": "source inspection only; repository code was not executed",
    }
