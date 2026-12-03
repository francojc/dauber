"""Tests for dauber.core.config."""

import pytest

from dauber.core.config import Config


def test_defaults(monkeypatch):
    """Config loads with defaults when env vars are empty."""
    monkeypatch.delenv("CANVAS_BASE_URL", raising=False)
    cfg = Config(canvas_api_key="test-token")
    assert cfg.canvas_base_url == ""
    assert cfg.api_timeout == 30
    assert cfg.cache_ttl == 300


def test_trailing_slash_stripped():
    cfg = Config(
        canvas_api_key="t",
        canvas_base_url="https://example.com/",
    )
    assert not cfg.canvas_base_url.endswith("/")


def test_validate_missing_base_url(monkeypatch):
    monkeypatch.delenv("CANVAS_BASE_URL", raising=False)
    cfg = Config(canvas_api_key="t")
    with pytest.raises(ValueError, match="CANVAS_BASE_URL"):
        cfg.validate_config()


def test_validate_missing_token():
    cfg = Config(canvas_api_key="", canvas_base_url="https://canvas.test")
    with pytest.raises(ValueError, match="CANVAS_API_KEY"):
        cfg.validate_config()


def test_validate_with_token():
    cfg = Config(canvas_api_key="some-token", canvas_base_url="https://canvas.test")
    cfg.validate_config()  # should not raise
