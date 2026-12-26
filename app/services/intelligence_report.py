import json
from pathlib import Path
from typing import Any


def report_as_json(report: dict[str, Any], *, indent: int = 2) -> str:
    return json.dumps(report, indent=indent, ensure_ascii=False, sort_keys=True)


def save_report(report: dict[str, Any], destination: str | Path) -> Path:
    """Save a report only to an explicitly supplied destination."""
    target = Path(destination).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report_as_json(report), encoding="utf-8")
    return target
