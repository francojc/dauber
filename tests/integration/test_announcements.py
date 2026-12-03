"""Live Canvas sandbox test for announcement scheduling, locking, and HTML.

Creates a future-dated announcement (hidden until 2030), verifies the
schedule and raw HTML round-trip, clears both dates, and deletes it.

Run explicitly with:
    CANVAS_SANDBOX_COURSE_ID=23788 CANVAS_SANDBOX_WRITE_ENABLED=1 \
      uv run python -m pytest tests/integration/test_announcements.py -m integration -rs
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from dateutil.parser import isoparse

from dauber.core.client import CanvasClient
from dauber.services.discussions import (
    create_discussion,
    get_discussion,
    list_discussions,
    update_discussion,
)

pytestmark = [pytest.mark.integration, pytest.mark.sandbox_write]

_POST_AT = "2030-01-08T08:00:00-05:00"
_LOCK_AT = "2030-01-15T08:00:00-05:00"
_HTML = '<p>¡Hola! <strong>dauber</strong> &amp; "comillas"</p>'


def _same_instant(a: str | None, b: str) -> bool:
    return a is not None and isoparse(a) == isoparse(b)


async def test_announcement_schedule_lock_and_html_roundtrip(
    sandbox_client: CanvasClient, sandbox_course_id: str
) -> None:
    title = f"[dauber-test] announcement {uuid4().hex[:8]}"
    topic_id: str | None = None
    try:
        created = await create_discussion(
            sandbox_client,
            sandbox_course_id,
            title,
            _HTML,
            is_announcement=True,
            published=True,
            delayed_post_at=_POST_AT,
            lock_at=_LOCK_AT,
        )
        topic_id = str(created["id"])
        assert created["is_announcement"] is True
        assert _same_instant(created["delayed_post_at"], _POST_AT)
        assert _same_instant(created["lock_at"], _LOCK_AT)
        assert created["html_url"].endswith(f"/discussion_topics/{topic_id}")

        shown = await get_discussion(sandbox_client, sandbox_course_id, topic_id)
        assert "<strong>dauber</strong>" in shown["message_html"]
        assert "dauber" in shown["message"]
        assert "<strong>" not in shown["message"]

        listed = await list_discussions(
            sandbox_client, sandbox_course_id, only_announcements=True
        )
        row = next(r for r in listed if str(r["id"]) == topic_id)
        assert _same_instant(row["delayed_post_at"], _POST_AT)

        moved = await update_discussion(
            sandbox_client,
            sandbox_course_id,
            topic_id,
            lock_at="2030-01-22T08:00:00-05:00",
        )
        assert _same_instant(moved["lock_at"], "2030-01-22T08:00:00-05:00")
        assert _same_instant(moved["delayed_post_at"], _POST_AT)

        cleared = await update_discussion(
            sandbox_client,
            sandbox_course_id,
            topic_id,
            clear_lock_at=True,
        )
        assert cleared["lock_at"] is None
    finally:
        if topic_id is not None:
            await sandbox_client.request(
                "delete",
                f"/courses/{sandbox_course_id}/discussion_topics/{topic_id}",
            )


async def test_date_edits_keep_draft_unpublished(
    sandbox_client: CanvasClient, sandbox_course_id: str
) -> None:
    """Canvas auto-publishes a draft on date edits (set/clear lock_at,
    clear delayed_post_at); update_discussion must resend the draft state. Uses a draft discussion
    (announcements cannot be drafts), so nothing is ever visible."""
    title = f"[dauber-test] draft clear {uuid4().hex[:8]}"
    topic_id: str | None = None
    try:
        created = await create_discussion(
            sandbox_client,
            sandbox_course_id,
            title,
            "<p>draft</p>",
            published=False,
            delayed_post_at=_POST_AT,
        )
        topic_id = str(created["id"])
        assert created["published"] is False

        cleared = await update_discussion(
            sandbox_client,
            sandbox_course_id,
            topic_id,
            clear_delayed_post_at=True,
        )
        assert cleared["delayed_post_at"] is None
        assert cleared["published"] is False

        locked = await update_discussion(
            sandbox_client, sandbox_course_id, topic_id, lock_at=_LOCK_AT
        )
        assert locked["published"] is False

        unlocked = await update_discussion(
            sandbox_client, sandbox_course_id, topic_id, clear_lock_at=True
        )
        assert unlocked["lock_at"] is None
        assert unlocked["published"] is False
    finally:
        if topic_id is not None:
            await sandbox_client.request(
                "delete",
                f"/courses/{sandbox_course_id}/discussion_topics/{topic_id}",
            )
