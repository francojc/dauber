"""Tests for dauber.core.credentials (env-first key + configurable command)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from dauber.core.credentials import CredentialError, load_config, run_key_command

BASE = "https://canvas.example.edu"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for var in ("CANVAS_API_KEY", "CANVAS_BASE_URL", "CANVAS_API_KEY_COMMAND"):
        monkeypatch.delenv(var, raising=False)


def _script(tmp_path: Path, body: str) -> str:
    """Write a Python stub and return a command string that runs it."""
    path = tmp_path / "stub.py"
    path.write_text(body, encoding="utf-8")
    return f"{sys.executable} {path}"


def _echo_key(tmp_path: Path, key: str = "secret-from-command") -> str:
    return _script(tmp_path, f"print({key!r})\nprint('login: me')\n")


# -- run_key_command ---------------------------------------------------------


def test_run_key_command_returns_first_line(tmp_path):
    assert run_key_command(_echo_key(tmp_path)) == "secret-from-command"


def test_run_key_command_nonzero_exit(tmp_path):
    cmd = _script(
        tmp_path,
        "import sys\nsys.stderr.write('gpg: decryption failed')\nsys.exit(2)\n",
    )
    with pytest.raises(CredentialError, match="exited with status 2") as exc:
        run_key_command(cmd)
    assert "gpg: decryption failed" in str(exc.value)


def test_run_key_command_empty_output(tmp_path):
    with pytest.raises(CredentialError, match="no output"):
        run_key_command(_script(tmp_path, "print('')\n"))


def test_run_key_command_not_found():
    with pytest.raises(CredentialError, match="not found"):
        run_key_command("definitely-not-a-real-binary-xyz show key")


def test_run_key_command_timeout(tmp_path):
    cmd = _script(tmp_path, "import time\ntime.sleep(5)\n")
    with pytest.raises(CredentialError, match="timed out"):
        run_key_command(cmd, timeout=0.5)


def test_run_key_command_empty_string():
    with pytest.raises(CredentialError, match="empty"):
        run_key_command("   ")


# -- load_config: API key ----------------------------------------------------


def test_env_key_wins_and_command_not_run(monkeypatch, tmp_path):
    monkeypatch.setenv("CANVAS_API_KEY", "env-key")
    marker = tmp_path / "ran"
    cmd = _script(tmp_path, f"open({str(marker)!r}, 'w').close()\nprint('cmd-key')\n")
    cfg = load_config(
        global_cfg={"canvas_base_url": BASE, "canvas_api_key_command": cmd},
        local_cfg={},
    )
    assert cfg.canvas_api_key == "env-key"
    assert not marker.exists()


def test_global_command_used_when_env_missing(tmp_path):
    cfg = load_config(
        global_cfg={
            "canvas_base_url": BASE,
            "canvas_api_key_command": _echo_key(tmp_path),
        },
        local_cfg={},
    )
    assert cfg.canvas_api_key == "secret-from-command"


def test_env_command_overrides_global_command(monkeypatch, tmp_path):
    env_cmd = _script(tmp_path, "print('env-cmd-key')\n")
    monkeypatch.setenv("CANVAS_API_KEY_COMMAND", env_cmd)
    cfg = load_config(
        global_cfg={
            "canvas_base_url": BASE,
            "canvas_api_key_command": "definitely-not-a-real-binary-xyz",
        },
        local_cfg={},
    )
    assert cfg.canvas_api_key == "env-cmd-key"


def test_no_key_source_raises_clean_error():
    with pytest.raises(CredentialError) as exc:
        load_config(global_cfg={"canvas_base_url": BASE}, local_cfg={})
    msg = str(exc.value)
    assert "CANVAS_API_KEY" in msg
    assert "canvas_api_key_command" in msg


def test_local_command_ignored_with_warning(tmp_path):
    warnings: list[str] = []
    with pytest.raises(CredentialError):
        load_config(
            global_cfg={"canvas_base_url": BASE},
            local_cfg={"canvas_api_key_command": _echo_key(tmp_path)},
            warn=warnings.append,
        )
    assert any("canvas_api_key_command" in w for w in warnings)


# -- load_config: base URL ---------------------------------------------------


def test_base_url_from_env(monkeypatch):
    monkeypatch.setenv("CANVAS_API_KEY", "k")
    monkeypatch.setenv("CANVAS_BASE_URL", "https://env.example.edu/")
    cfg = load_config(global_cfg={"canvas_base_url": BASE}, local_cfg={})
    assert cfg.canvas_base_url == "https://env.example.edu"


def test_base_url_from_global_config(monkeypatch):
    monkeypatch.setenv("CANVAS_API_KEY", "k")
    cfg = load_config(global_cfg={"canvas_base_url": BASE + "/"}, local_cfg={})
    assert cfg.canvas_base_url == BASE
    assert cfg.canvas_api_url == BASE + "/api/v1"


def test_base_url_missing_raises_without_running_command(tmp_path):
    marker = tmp_path / "ran"
    cmd = _script(tmp_path, f"open({str(marker)!r}, 'w').close()\nprint('k')\n")
    with pytest.raises(CredentialError, match="base URL"):
        load_config(global_cfg={"canvas_api_key_command": cmd}, local_cfg={})
    assert not marker.exists()


def test_local_base_url_ignored_with_warning(monkeypatch):
    monkeypatch.setenv("CANVAS_API_KEY", "k")
    warnings: list[str] = []
    with pytest.raises(CredentialError, match="base URL"):
        load_config(
            global_cfg={},
            local_cfg={"canvas_base_url": "https://evil.example.com"},
            warn=warnings.append,
        )
    assert any("canvas_base_url" in w for w in warnings)
