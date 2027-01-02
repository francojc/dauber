"""Live Canvas sandbox test: assess setup → update → submit dry run.

Creates a temporary published assignment with an existing rubric, submits to it
as the token's own user (who must be enrolled as a student in the sandbox), and
runs the CLI commands the assess-* skills use. Stops at the dry run: no grade is
ever posted. Deleting the assignment removes the submission and rubric link.

Run explicitly with:
    CANVAS_SANDBOX_COURSE_ID=23788 CANVAS_SANDBOX_WRITE_ENABLED=1 \
      uv run python -m pytest tests/integration/test_assess_workflow.py -m integration -rs
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Iterator
from typing import Any
from uuid import uuid4

import httpx
import pytest
from typer.testing import CliRunner

from dauber.cli.app import app
from dauber.core.client import CanvasClient
from dauber.core.credentials import load_config
from dauber.services.assignments import create_assignment
from dauber.services.grading import get_submission
from dauber.services.rubrics import attach_rubric, list_rubrics

pytestmark = [pytest.mark.integration, pytest.mark.sandbox_write]


def _canvas(call: Callable[[CanvasClient], Awaitable[Any]]) -> Any:
    """Run one async step on its own client, since the CLI owns its event loop."""

    async def run() -> Any:
        client = CanvasClient(load_config())
        try:
            return await call(client)
        finally:
            await client.close()

    return asyncio.run(run())


@pytest.fixture()
def submitted_assignment(sandbox_course_id: str) -> Iterator[tuple[str, str]]:
    course = sandbox_course_id
    rubrics = _canvas(lambda c: list_rubrics(c, course))
    if not rubrics:
        pytest.skip("sandbox course has no rubric to attach")
    created = _canvas(
        lambda c: create_assignment(
            c,
            course,
            f"[dauber-test] assess workflow {uuid4().hex[:8]}",
            points_possible=1,
            submission_types=["online_text_entry"],
            published=True,
        )
    )
    path = f"/courses/{course}/assignments/{created['id']}"
    try:
        _canvas(
            lambda c: attach_rubric(
                c, course, str(rubrics[0]["id"]), str(created["id"])
            )
        )
        try:
            sub = _canvas(
                lambda c: c.request(
                    "post",
                    f"{path}/submissions",
                    form_data=[
                        ("submission[submission_type]", "online_text_entry"),
                        ("submission[body]", "<p>[dauber-test] hola</p>"),
                    ],
                )
            )
        except httpx.HTTPStatusError as exc:
            pytest.skip(f"cannot submit as the token user: {exc.response.status_code}")
        yield str(created["id"]), str(sub["user_id"])
    finally:
        _canvas(lambda c: c.request("delete", path))


def _dauber(*args: str) -> Any:
    result = CliRunner().invoke(app, ["--format", "json", *args])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_assess_setup_update_dry_run(
    submitted_assignment: tuple[str, str],
    sandbox_course_id: str,
    tmp_path,
    monkeypatch,
) -> None:
    assignment_id, user_id = submitted_assignment
    monkeypatch.chdir(tmp_path)
    course = ("--course", sandbox_course_id)

    setup = _dauber("assess", "setup", *course, assignment_id, "--anonymize")
    assert setup["submissions"] == 1
    file = setup["file"]
    data = json.loads((tmp_path / file).read_text(encoding="utf-8"))
    entry = data["assessments"][0]
    assert str(entry["user_id"]) == user_id
    assert entry["user_name"] == entry["user_email"] == ""
    assert entry["submission_text"] == "[dauber-test] hola"

    criterion = next(iter(data["rubric"]["criteria"]))
    rubric = json.dumps({criterion: {"points": 1, "justification": "Bien"}})
    _dauber("assess", "update", file, user_id, "--rubric-json", rubric, "--reviewed")
    _dauber("assess", "update", file, user_id, "--approved")

    plan = _dauber("assess", "submit", file, *course, assignment_id)
    assert plan["dry_run"] is True
    assert plan["would_submit"] == [
        {"user_id": user_id, "points": 1.0, "canvas_score": None}
    ]
    after = _canvas(
        lambda c: get_submission(c, sandbox_course_id, assignment_id, user_id)
    )
    assert after["score"] is None
    assert after["workflow_state"] == "submitted"
