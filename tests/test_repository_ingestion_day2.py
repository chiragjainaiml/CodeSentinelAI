import zipfile

import pytest

from app.services.repository_ingestion import (
    RepositoryIngestionError,
    RepositoryIngestionService,
)


def test_github_url_parser_accepts_valid_url():
    assert RepositoryIngestionService.parse_github_url(
        "https://github.com/openai/example"
    ) == ("openai", "example")


@pytest.mark.parametrize("url", [
    "http://github.com/a/b",
    "https://github.com/a",
    "https://evil.example/a/b",
    "https://github.com/a/b?redirect=evil",
])
def test_github_url_parser_rejects_invalid_url(url):
    with pytest.raises(RepositoryIngestionError):
        RepositoryIngestionService.parse_github_url(url)


def test_inspect_directory_detects_languages(tmp_path):
    (tmp_path / "main.py").write_text("print('ok')", encoding="utf-8")
    (tmp_path / "app.js").write_text("console.log('ok')", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "ignored.js").write_text("x", encoding="utf-8")
    info = RepositoryIngestionService().inspect_directory(tmp_path)
    assert info.file_count == 2
    assert info.languages["Python"] == 1
    assert info.languages["JavaScript"] == 1