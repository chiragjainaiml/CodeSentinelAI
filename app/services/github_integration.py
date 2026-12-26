from __future__ import annotations
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_REPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_BRANCH = re.compile(r"^[A-Za-z0-9_./-]{1,200}$")


def create_pull_request(owner: str, repo: str, head: str, base: str, title: str, body: str = "") -> dict:
    """Create a PR for an already-pushed branch. Never creates or pushes branches."""
    for value, label in ((owner, "owner"), (repo, "repo")):
        if not _REPO.fullmatch(value) or value in {".", ".."}:
            raise ValueError(f"Invalid GitHub {label}.")
    for value, label in ((head, "head"), (base, "base")):
        if not _BRANCH.fullmatch(value) or ".." in value or value.startswith("/"):
            raise ValueError(f"Invalid GitHub {label} branch.")
    if head == base:
        raise ValueError("Head and base branches must be different.")
    if not title.strip() or len(title) > 256 or len(body) > 5000:
        raise ValueError("PR title is required (max 256 chars); body max is 5000 chars.")
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        raise RuntimeError("GITHUB_TOKEN is not configured. No GitHub request was made.")
    payload = json.dumps({"title": title.strip(), "head": head, "base": base, "body": body}).encode("utf-8")
    request = Request(
        f"https://api.github.com/repos/{owner}/{repo}/pulls",
        data=payload,
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json", "User-Agent": "CodeSentinelAI"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            data = json.loads(response.read(1_000_000).decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read(4000).decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"GitHub connection failed: {exc}") from exc
    return {"status": "created", "number": data.get("number"), "url": data.get("html_url"), "state": data.get("state"), "head": head, "base": base}
