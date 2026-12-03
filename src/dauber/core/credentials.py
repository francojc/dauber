"""Resolve Canvas credentials: environment first, then global config.

API key order (first hit wins):

1. ``CANVAS_API_KEY`` environment variable
2. ``CANVAS_API_KEY_COMMAND`` environment variable (command to run)
3. ``canvas_api_key_command`` in the global config, e.g.
   ``"pass show API/CANVAS_API_KEY"``

Base URL order: ``CANVAS_BASE_URL`` env, then ``canvas_base_url`` in the
global config. There is no default host.

Both config keys are honoured only in the global config. A local
``dauber/config.toml`` lives in a course repo that may be cloned from
elsewhere; it must not be able to run commands or redirect the token to
another host.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from collections.abc import Callable
from typing import Any

from dauber.core.config import Config

from dauber.core.config_files import (
    GLOBAL_ONLY_FIELDS,
    read_global_config,
    read_local_config,
)

KEY_COMMAND_FIELD = "canvas_api_key_command"
BASE_URL_FIELD = "canvas_base_url"
DEFAULT_COMMAND_TIMEOUT = 30.0


class CredentialError(ValueError):
    """Credentials could not be resolved. Message is safe to show."""


def _warn_stderr(msg: str) -> None:
    print(f"Warning: {msg}", file=sys.stderr)


def run_key_command(command: str, *, timeout: float = DEFAULT_COMMAND_TIMEOUT) -> str:
    """Run *command* without a shell and return the first stdout line.

    The secret is never included in error messages.
    """
    argv = shlex.split(command)
    if not argv:
        raise CredentialError(f"{KEY_COMMAND_FIELD} is empty.")
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        raise CredentialError(
            f"API key command not found: {argv[0]!r} (from {command!r})."
        ) from None
    except subprocess.TimeoutExpired:
        raise CredentialError(
            f"API key command timed out after {timeout:g}s: {command!r}."
        ) from None

    if proc.returncode != 0:
        detail = proc.stderr.strip()
        suffix = f": {detail}" if detail else ""
        raise CredentialError(
            f"API key command {command!r} exited with status {proc.returncode}{suffix}"
        )
    lines = proc.stdout.splitlines()
    key = lines[0].strip() if lines else ""
    if not key:
        raise CredentialError(f"API key command {command!r} produced no output.")
    return key


def load_config(
    *,
    global_cfg: dict[str, Any] | None = None,
    local_cfg: dict[str, Any] | None = None,
    warn: Callable[[str], None] = _warn_stderr,
) -> Config:
    """Build a validated :class:`Config` from env and config files.

    Args:
        global_cfg: Parsed global config. Read from disk when ``None``.
        local_cfg: Parsed local config, checked only for misplaced
            global-only keys. Read from disk when ``None``.
        warn: Sink for non-fatal warnings.

    Raises:
        CredentialError: base URL or API key unavailable.
    """
    if global_cfg is None:
        global_cfg = read_global_config()
    if local_cfg is None:
        local_cfg = read_local_config()

    for field in GLOBAL_ONLY_FIELDS:
        if local_cfg.get(field):
            warn(
                f"ignoring {field} in local dauber/config.toml; "
                "set it in the global config instead."
            )

    # Base URL first: never run the key command if we could not use the key.
    base_url = os.environ.get("CANVAS_BASE_URL") or str(
        global_cfg.get(BASE_URL_FIELD) or ""
    )
    if not base_url.strip():
        raise CredentialError(
            "Canvas base URL not set. Export CANVAS_BASE_URL or add "
            f'{BASE_URL_FIELD} = "https://<school>.instructure.com" '
            "to the global config (~/.config/dauber/config.toml)."
        )

    key = os.environ.get("CANVAS_API_KEY", "")
    if not key:
        command = os.environ.get("CANVAS_API_KEY_COMMAND") or str(
            global_cfg.get(KEY_COMMAND_FIELD) or ""
        )
        if command.strip():
            key = run_key_command(command)
    if not key:
        raise CredentialError(
            "Canvas API key not found. Export CANVAS_API_KEY or add "
            f'{KEY_COMMAND_FIELD} = "pass show API/CANVAS_API_KEY" '
            "to the global config (~/.config/dauber/config.toml)."
        )

    return Config(canvas_api_key=key, canvas_base_url=base_url.strip())
