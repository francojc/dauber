"""Live Canvas sandbox test: rubrics attach really creates an association.

Regression for the pre-0.1.17 bug where PUT /rubrics/:id returned 200 and
attached nothing. Uses the first existing rubric in the sandbox course and a
temporary unpublished assignment; deleting the assignment removes the link.

Run explicitly with:
    CANVAS_SANDBOX_COURSE_ID=23788 CANVAS_SANDBOX_WRITE_ENABLED=1 \
      uv run python -m pytest tests/integration/test_rubric_attach.py -m integration -rs
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from dauber.core.client import CanvasClient
from dauber.services.assignments import create_assignment, get_assignment
from dauber.services.rubrics import attach_rubric, list_rubrics

pytestmark = [pytest.mark.integration, pytest.mark.sandbox_write]


async def test_attach_rubric_links_assignment(
    sandbox_client: CanvasClient, sandbox_course_id: str
) -> None:
    rubrics = await list_rubrics(sandbox_client, sandbox_course_id)
    if not rubrics:
        pytest.skip("sandbox course has no rubric to attach")
    rubric_id = str(rubrics[0]["id"])

    assignment_id: str | None = None
    try:
        created = await create_assignment(
            sandbox_client,
            sandbox_course_id,
            f"[dauber-test] rubric attach {uuid4().hex[:8]}",
            points_possible=1,
        )
        assignment_id = str(created["id"])
        result = await attach_rubric(
            sandbox_client,
            sandbox_course_id,
            rubric_id,
            assignment_id,
            use_for_grading=True,
        )
        assert str(result["assignment_id"]) == assignment_id

        fetched = await get_assignment(sandbox_client, sandbox_course_id, assignment_id)
        assert fetched["rubric"], "assignment has no rubric after attach"
        assert str((fetched["rubric_settings"] or {}).get("id")) == rubric_id
    finally:
        if assignment_id is not None:
            await sandbox_client.request(
                "delete",
                f"/courses/{sandbox_course_id}/assignments/{assignment_id}",
            )
