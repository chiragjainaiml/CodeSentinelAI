from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from app.services.code_intelligence import IGNORED_DIRS, LANGUAGES, MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_BYTES, analyze_repository

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _item(rule: str, severity: str, message: str, file: str,
          line: int | None, snippet: str = "") -> dict[str, Any]:
    return {
        "rule_id": rule,
        "severity": severity,
        "message": message,
        "file": file,
        "line": line,
        "snippet": snippet[:240],
    }


def _python_deep_scan(source: str, relative: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    findings: list[dict[str, Any]] = []
    definitions: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return findings, definitions, imports

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append({
                "name": node.name,
                "kind": "function",
                "file": relative,
                "line": node.lineno,
                "parameters": len(node.args.args),
                "async": isinstance(node, ast.AsyncFunctionDef),
            })

            positional_defaults = list(node.args.defaults)
            kw_defaults = [value for value in node.args.kw_defaults if value is not None]
            for default in positional_defaults + kw_defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(_item(
                        "python_mutable_default", "medium",
                        "Mutable default argument can be shared between function calls.",
                        relative, node.lineno, node.name
                    ))
                    break

        elif isinstance(node, ast.ClassDef):
            definitions.append({
                "name": node.name,
                "kind": "class",
                "file": relative,
                "line": node.lineno,
                "bases": [
                    base.id if isinstance(base, ast.Name)
                    else base.attr if isinstance(base, ast.Attribute)
                    else "unknown"
                    for base in node.bases
                ],
            })

        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.append({"module": alias.name, "file": relative, "line": node.lineno})

        elif isinstance(node, ast.ImportFrom):
            imports.append({
                "module": "." * node.level + (node.module or ""),
                "file": relative,
                "line": node.lineno,
            })

        elif isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""

            if name in {"assertEqual", "assertTrue", "assertFalse"}:
                pass

            if name in {"md5", "sha1"}:
                findings.append(_item(
                    "python_weak_hash", "medium",
                    f"{name} is not suitable for security-sensitive hashing.",
                    relative, getattr(node, "lineno", None), name
                ))

            if name == "load" and isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "yaml":
                has_safe_loader = any(
                    keyword.arg == "Loader"
                    and isinstance(keyword.value, ast.Attribute)
                    and keyword.value.attr == "SafeLoader"
                    for keyword in node.keywords
                )
                if not has_safe_loader:
                    findings.append(_item(
                        "python_yaml_unsafe_load", "high",
                        "yaml.load without an explicit SafeLoader may construct unsafe objects.",
                        relative, getattr(node, "lineno", None), "yaml.load"
                    ))

            if name in {"get", "post", "put", "delete", "request"}:
                for keyword in node.keywords:
                    if keyword.arg == "verify" and isinstance(keyword.value, ast.Constant) and keyword.value.value is False:
                        findings.append(_item(
                            "python_tls_verify_disabled", "high",
                            "TLS certificate verification is disabled for an HTTP request.",
                            relative, getattr(node, "lineno", None), "verify=False"
                        ))

    return findings, definitions, imports


def deep_analyze_repository(root: str | Path) -> dict[str, Any]:
    base = Path(root).expanduser().resolve()
    if not base.exists() or not base.is_dir():
        raise ValueError("Repository path must be an existing directory.")

    # Reuse the bounded inventory and baseline analyzer from Days 6-10.
    baseline = analyze_repository(base)
    findings: list[dict[str, Any]] = list(baseline["findings"])
    definitions: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []
    python_files = 0
    scanned_bytes = 0
    scanned_files = 0

    for path in base.rglob("*.py"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.is_symlink() or not path.is_file():
            continue
        if scanned_files >= MAX_FILES:
            break
        try:
            size = path.stat().st_size
            if size > MAX_FILE_BYTES or scanned_bytes + size > MAX_TOTAL_BYTES:
                continue
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        scanned_files += 1
        scanned_bytes += size
        python_files += 1
        relative = path.relative_to(base).as_posix()
        extra_findings, file_definitions, file_imports = _python_deep_scan(source, relative)
        findings.extend(extra_findings)
        definitions.extend(file_definitions)
        imports.extend(file_imports)

    # Build a conservative local module graph from import statements.
    known_modules: set[str] = set()
    for item in imports:
        module = item["module"].lstrip(".")
        if module:
            known_modules.add(module)

    graph: dict[str, list[str]] = {}
    for item in imports:
        source_file = item["file"]
        module = item["module"]
        if module.startswith("."):
            target = module.lstrip(".").replace(".", "/")
            if target:
                candidate = (Path(source_file).parent / target).as_posix()
                graph.setdefault(source_file, []).append(candidate)
        elif module:
            graph.setdefault(source_file, []).append(module)

    unique: dict[tuple[str, str, int | None], dict[str, Any]] = {}
    for finding in findings:
        key = (finding["rule_id"], finding["file"], finding["line"])
        unique[key] = finding
    findings = sorted(
        unique.values(),
        key=lambda item: (
            SEVERITY_ORDER.get(item["severity"], 5),
            item["file"],
            item["line"] or 0,
            item["rule_id"],
        ),
    )

    severity_counts = {
        level: sum(1 for finding in findings if finding["severity"] == level)
        for level in ("critical", "high", "medium", "low", "info")
    }

    return {
        "schema_version": "1.1",
        "repository": baseline["repository"],
        "summary": {
            **baseline["summary"],
            "finding_count": len(findings),
            "severity_counts": severity_counts,
            "python_files_deep_scanned": python_files,
        },
        "languages": baseline["languages"],
        "architecture": {
            "definitions": definitions,
            "definition_count": len(definitions),
            "imports": imports,
            "import_count": len(imports),
            "module_graph": graph,
            "files_with_imports": len(graph),
        },
        "findings": findings,
        "analysis_capabilities": [
            "bounded source inventory",
            "Python AST function and class extraction",
            "Python import relationship mapping",
            "deterministic security and reliability heuristics",
        ],
        "execution_policy": "source inspection only; repository code was not executed",
        "limitations": [
            "Static heuristics can produce false positives and false negatives.",
            "Import graph is an approximation, not a full language server index.",
            "Only Python receives AST-based deep analysis in this milestone.",
            "This report is not a security certification.",
        ],
    }
