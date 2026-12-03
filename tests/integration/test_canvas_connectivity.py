"""Canvas sandbox connectivity integration test.

Run explicitly with:
    uv run python -m pytest tests/integration/ -m integration
"""

from __future__ import annotations

import os

import pytest

from dauber.core.client import CanvasClient
from dauber.core.credentials import load_config
from dauber.services.courses import get_course

pytestmark = pytest.mark.integration


async def test_canvas_sandbox_course_connectivity() -> None:
    """Verify credentials can read the configured sandbox course."""
    config = load_config()
    course_id = os.environ["CANVAS_SANDBOX_COURSE_ID"]
    client = CanvasClient(config)
    try:
        course = await get_course(client, course_id)
    finally:
        await client.close()

    assert str(course["id"])
    assert course["name"]
