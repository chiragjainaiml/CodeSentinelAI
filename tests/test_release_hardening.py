import os
import pytest
from app.core.security import api_key_required, is_authorized

def test_production_requires_api_key_even_without_opt_in(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("CODE_SENTINEL_REQUIRE_API_KEY", raising=False)
    assert api_key_required() is True

def test_development_keeps_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "0")
    assert api_key_required() is False
    monkeypatch.setenv("CODE_SENTINEL_REQUIRE_API_KEY", "true")
    assert api_key_required() is True

def test_empty_or_wrong_api_key_is_never_authorized(monkeypatch):
    monkeypatch.setenv("CODE_SENTINEL_API_KEY", "release-test-secret")
    assert is_authorized(None) is False
    assert is_authorized("") is False
    assert is_authorized("wrong") is False
    assert is_authorized("release-test-secret") is True
