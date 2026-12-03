"""Shared gating and fixtures for opt-in Canvas sandbox integration tests.

Run explicitly with:
    CANVAS_SANDBOX_COURSE_ID=23788 CANVAS_SANDBOX_WRITE_ENABLED=1 \
      uv run python -m pytest tests/integration/ -m integration -rs

Credentials resolve exactly as in the CLI (``core/credentials.py``):
``CANVAS_API_KEY`` / ``CANVAS_BASE_URL`` env first, then the global
config (``canvas_api_key_command``, ``canvas_base_url``). The key command
runs only if a test needs a client.

Every test that writes to Canvas must use the ``sandbox_write`` marker;
it is skipped unless ``CANVAS_SANDBOX_WRITE_ENABLED=1``.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest

from dauber.core.client import CanvasClient
from dauber.core.credentials import BASE_URL_FIELD, KEY_COMMAND_FIELD, load_config
from dauber.core.config_files import read_global_config


def _credential_problems() -> list[str]:
    """Report missing credential *sources* without running any command."""
    problems: list[str] = []
    global_cfg = read_global_config()
    if not (os.getenv("CANVAS_BASE_URL") or global_cfg.get(BASE_URL_FIELD)):
        problems.append(f"CANVAS_BASE_URL (or global {BASE_URL_FIELD})")
    if not (
        os.getenv("CANVAS_API_KEY")
        or os.getenv("CANVAS_API_KEY_COMMAND")
        or global_cfg.get(KEY_COMMAND_FIELD)
    ):
        problems.append(f"CANVAS_API_KEY (or global {KEY_COMMAND_FIELD})")
    return problems


def sandbox_problems(*, write: bool = False) -> list[str]:
    """List unmet requirements for running sandbox tests."""
    problems = _credential_problems()
    if not os.getenv("CANVAS_SANDBOX_COURSE_ID"):
        problems.append("CANVAS_SANDBOX_COURSE_ID")
        if os.getenv("CANVAS_SANDBOX_ID"):
            problems.append(
                "(CANVAS_SANDBOX_ID set; expected CANVAS_SANDBOX_COURSE_ID)"
            )
    if write and os.getenv("CANVAS_SANDBOX_WRITE_ENABLED") != "1":
        problems.append("CANVAS_SANDBOX_WRITE_ENABLED=1")
    return problems


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "sandbox_write: test creates/updates/deletes Canvas content; "
        "requires CANVAS_SANDBOX_WRITE_ENABLED=1",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    for item in items:
        if "integration" not in item.keywords:
            continue
        write = "sandbox_write" in item.keywords
        problems = sandbox_problems(write=write)
        if problems:
            item.add_marker(
                pytest.mark.skip(
                    reason=f"missing required environment: {', '.join(problems)}"
                )
            )


@pytest.fixture()
def sandbox_course_id() -> str:
    return os.environ["CANVAS_SANDBOX_COURSE_ID"]


@pytest.fixture()
async def sandbox_client() -> AsyncIterator[CanvasClient]:
    client = CanvasClient(load_config())
    try:
        yield client
    finally:
        await client.close()
