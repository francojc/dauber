"""Discussions service — list, detail, create, and update."""

from __future__ import annotations

from html.parser import HTMLParser
from typing import Any

import httpx

from dauber.core.client import CanvasClient
from dauber.services import CanvasError


class _HTMLStripper(HTMLParser):
    """Minimal HTML tag stripper using stdlib HTMLParser."""

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts).strip()


def _strip_html(text: str | None) -> str:
    """Remove HTML tags from *text*, returning plain text."""
    if not text:
        return ""
    stripper = _HTMLStripper()
    stripper.feed(text)
    return stripper.get_text()


_DATE_FIELDS = frozenset({"delayed_post_at", "lock_at"})


def _project_topic(t: dict[str, Any]) -> dict[str, Any]:
    """Common projection for topic list/create/update output."""
    return {
        "id": t["id"],
        "title": t.get("title", ""),
        "published": t.get("published", False),
        "posted_at": t.get("posted_at", ""),
        "delayed_post_at": t.get("delayed_post_at"),
        "lock_at": t.get("lock_at"),
        "pinned": t.get("pinned", False),
        "is_announcement": t.get("is_announcement", False),
        "html_url": t.get("html_url", ""),
    }


async def list_discussions(
    client: CanvasClient,
    course_id: str,
    *,
    only_announcements: bool = False,
) -> list[dict[str, Any]]:
    """Fetch all discussion topics for a course.

    Returns:
        List of discussion dicts with projected fields.
    """
    params: dict[str, Any] = {}
    if only_announcements:
        params["only_announcements"] = True

    try:
        topics = await client.get_paginated(
            f"/courses/{course_id}/discussion_topics",
            params=params,
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to list discussions for course {course_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return [_project_topic(t) for t in topics]


async def get_discussion(
    client: CanvasClient,
    course_id: str,
    topic_id: str,
) -> dict[str, Any]:
    """Fetch a single discussion topic."""
    try:
        t = await client.request(
            "get",
            f"/courses/{course_id}/discussion_topics/{topic_id}",
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to get discussion {topic_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    raw_message = t.get("message", "") or ""
    return {
        **_project_topic(t),
        "message": _strip_html(raw_message),
        "message_html": raw_message,
        "discussion_type": t.get("discussion_type", ""),
    }


async def create_discussion(
    client: CanvasClient,
    course_id: str,
    title: str,
    message: str = "",
    *,
    is_announcement: bool = False,
    published: bool = False,
    pinned: bool = False,
    discussion_type: str | None = None,
    delayed_post_at: str | None = None,
    lock_at: str | None = None,
) -> dict[str, Any]:
    """Create a new discussion topic in a course.

    ``delayed_post_at`` keeps the topic hidden until that time (Canvas
    publishes it then); ``lock_at`` closes it. Both are ISO 8601 strings.
    """
    payload: dict[str, Any] = {
        "title": title,
        "message": message,
        "is_announcement": is_announcement,
        "published": published,
        "pinned": pinned,
    }
    if discussion_type is not None:
        payload["discussion_type"] = discussion_type
    if delayed_post_at is not None:
        payload["delayed_post_at"] = delayed_post_at
    if lock_at is not None:
        payload["lock_at"] = lock_at

    try:
        t = await client.request(
            "post",
            f"/courses/{course_id}/discussion_topics",
            data=payload,
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to create discussion: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return _project_topic(t)


async def update_discussion(
    client: CanvasClient,
    course_id: str,
    topic_id: str,
    *,
    clear_delayed_post_at: bool = False,
    clear_lock_at: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Update an existing discussion topic.

    Only non-None kwargs are sent. Clear flags send an explicit ``null``.

    Canvas publishes a draft topic whenever a date field is sent without
    ``published`` (verified live 2026-12-03 on sandbox 23788: setting or
    clearing ``lock_at``, clearing ``delayed_post_at``). Unless the caller
    sets ``published``, the current state is fetched and resent so a date
    edit never changes visibility.
    """
    payload = {k: v for k, v in kwargs.items() if v is not None}
    if clear_delayed_post_at:
        payload["delayed_post_at"] = None
    if clear_lock_at:
        payload["lock_at"] = None
    if "published" not in payload and _DATE_FIELDS & payload.keys():
        current = await get_discussion(client, course_id, topic_id)
        payload["published"] = bool(current["published"])
    if not payload:
        raise CanvasError("No fields to update.")

    try:
        t = await client.request(
            "put",
            f"/courses/{course_id}/discussion_topics/{topic_id}",
            data=payload,
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to update discussion {topic_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return _project_topic(t)
