from __future__ import annotations

import io
import re
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from uuid import uuid4

from app.core.pipeline_models import RepositoryInfo


GITHUB_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
SKIP_DIRS = {
    ".git", ".venv", "venv", "__pycache__", "node_modules",
    ".next", "dist", "build", ".idea", ".vscode"
}
LANGUAGE_BY_EXTENSION = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".java": "Java",
    ".c": "C", ".h": "C/C++", ".cpp": "C++", ".hpp": "C++",
    ".cs": "C#", ".go": "Go", ".rs": "Rust", ".php": "PHP",
    ".rb": "Ruby", ".swift": "Swift", ".kt": "Kotlin",
    ".html": "HTML", ".css": "CSS", ".scss": "CSS",
    ".json": "JSON", ".yaml": "YAML", ".yml": "YAML",
    ".md": "Markdown", ".sql": "SQL", ".sh": "Shell",
}
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_FILES = 2000
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_EXTRACTED = 20 * 1024 * 1024


class RepositoryIngestionError(ValueError):
    pass


class RepositoryIngestionService:
    def __init__(self, workspace: str | Path = "workspace"):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def parse_github_url(url: str) -> tuple[str, str]:
        match = GITHUB_URL_RE.fullmatch(url.strip())
        if not match:
            raise RepositoryIngestionError(
                "Only public GitHub repository URLs are supported, e.g. "
                "https://github.com/owner/repository"
            )
        owner, repo = match.groups()
        return owner, repo

    def ingest_github(self, url: str) -> RepositoryInfo:
        owner, repo = self.parse_github_url(url)
        archive_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"
        request = urllib.request.Request(
            archive_url,
            headers={"User-Agent": "CodeSentinelAI/0.1", "Accept": "application/vnd.github+json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                archive_bytes = response.read(MAX_ARCHIVE_BYTES + 1)
        except Exception as exc:
            raise RepositoryIngestionError(
                f"Could not download repository archive: {type(exc).__name__}: {exc}"
            ) from exc

        if len(archive_bytes) > MAX_ARCHIVE_BYTES:
            raise RepositoryIngestionError("Repository archive exceeds the 25 MB download limit.")

        destination = self.workspace / f"{owner}-{repo}-{uuid4().hex[:8]}"
        destination.mkdir(parents=True, exist_ok=False)

        try:
            with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
                members = [item for item in archive.infolist() if not item.is_dir()]
                if len(members) > MAX_FILES:
                    raise RepositoryIngestionError(f"Repository contains more than {MAX_FILES} files.")

                total_written = 0
                for item in members:
                    raw = item.filename.replace("\\", "/")
                    parts = PurePosixPath(raw).parts
                    if not parts or raw.startswith("/") or ".." in parts:
                        continue
                    if len(parts) < 2:
                        continue
                    relative = Path(*parts[1:])
                    if any(part in SKIP_DIRS for part in relative.parts):
                        continue
                    if item.file_size > MAX_FILE_BYTES:
                        continue
                    total_written += item.file_size
                    if total_written > MAX_TOTAL_EXTRACTED:
                        raise RepositoryIngestionError("Extracted repository exceeds the 20 MB safety limit.")
                    target = (destination / relative).resolve()
                    if destination not in target.parents:
                        continue
                    data = archive.read(item)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
        except RepositoryIngestionError:
            raise
        except Exception as exc:
            raise RepositoryIngestionError(f"Invalid repository ZIP archive: {exc}") from exc

        return self.inspect_directory(destination, repository_url=url)

    def inspect_directory(self, directory: str | Path, repository_url: str = "local://workspace") -> RepositoryInfo:
        root = Path(directory).resolve()
        if not root.exists() or not root.is_dir():
            raise RepositoryIngestionError("Repository directory does not exist.")
        files: list[str] = []
        languages: dict[str, int] = {}
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            if any(part in SKIP_DIRS for part in relative.parts):
                continue
            if len(files) >= MAX_FILES:
                break
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            files.append(relative.as_posix())
            language = LANGUAGE_BY_EXTENSION.get(path.suffix.lower(), "Other")
            languages[language] = languages.get(language, 0) + 1
        return RepositoryInfo(
            repository_url=repository_url,
            local_path=str(root),
            file_count=len(files),
            languages=dict(sorted(languages.items(), key=lambda item: (-item[1], item[0]))),
            files=sorted(files),
        )