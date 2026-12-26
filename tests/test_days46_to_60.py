import os
import pytest
from app.core.security import api_key_configured, api_key_required, is_authorized
from app.services.github_integration import create_pull_request


def test_api_key_comparison_and_missing_key(monkeypatch):
    monkeypatch.setenv("CODE_SENTINEL_API_KEY", "secret-test-key")
    assert api_key_configured() is True
    assert is_authorized("secret-test-key") is True
    assert is_authorized("wrong") is False
    assert is_authorized(None) is False


def test_api_key_required_flag(monkeypatch):
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "true")
    assert api_key_required() is True
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "0")
    assert api_key_required() is False


def test_github_pr_requires_token_before_network(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="GITHUB_TOKEN"):
        create_pull_request("owner", "repo", "feature", "main", "Test PR")


@pytest.mark.parametrize("args", [
    ("../bad", "repo", "feature", "main", "title"),
    ("owner", "repo", "main", "main", "title"),
    ("owner", "repo", "../main", "main", "title"),
    ("owner", "repo", "feature", "main", ""),
])
def test_github_pr_rejects_invalid_input_without_network(monkeypatch, args):
    monkeypatch.setenv("GITHUB_TOKEN", "dummy-token")
    with pytest.raises(ValueError):
        create_pull_request(*args)
