"""Assignments service — list, detail, create, and update."""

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


async def _get_assignment_group_lookup(
    client: CanvasClient,
    course_id: str,
) -> dict[int, dict[str, Any]]:
    """Fetch assignment groups once and index them by Canvas group ID."""
    try:
        groups = await client.get_paginated(
            f"/courses/{course_id}/assignment_groups",
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to list assignment groups for course {course_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return {group["id"]: group for group in groups}


def _assignment_group_fields(
    assignment: dict[str, Any],
    groups: dict[int, dict[str, Any]],
) -> dict[str, int | str | float | None]:
    """Project assignment-group metadata for an assignment."""
    assignment_group_id = assignment.get("assignment_group_id")
    if not isinstance(assignment_group_id, int):
        return {
            "assignment_group_id": None,
            "assignment_group_name": None,
            "assignment_group_weight": None,
        }

    group = groups.get(assignment_group_id)
    name = group.get("name") if group else None
    weight = group.get("group_weight") if group else None
    return {
        "assignment_group_id": assignment_group_id,
        "assignment_group_name": name if isinstance(name, str) else None,
        "assignment_group_weight": (
            float(weight) if isinstance(weight, int | float) else None
        ),
    }


async def list_assignment_groups(
    client: CanvasClient,
    course_id: str,
) -> list[dict[str, Any]]:
    """List a course's assignment groups (including empty ones)."""
    groups = await _get_assignment_group_lookup(client, course_id)
    return [
        {
            "id": g["id"],
            "name": g.get("name", ""),
            "group_weight": float(g.get("group_weight") or 0),
            "position": g.get("position"),
        }
        for g in sorted(groups.values(), key=lambda g: g.get("position") or 0)
    ]


async def _require_group(client: CanvasClient, course_id: str, group_id: int) -> None:
    """Canvas silently ignores unknown assignment_group_id; refuse instead."""
    groups = await _get_assignment_group_lookup(client, course_id)
    if group_id not in groups:
        known = ", ".join(f"{g['id']} ({g.get('name', '')})" for g in groups.values())
        raise CanvasError(
            f"Unknown assignment group {group_id} in course {course_id}. "
            f"Known groups: {known}."
        )


def _project_written(a: dict[str, Any]) -> dict[str, Any]:
    """Projection for create/update responses."""
    return {
        "id": a["id"],
        "name": a.get("name", ""),
        "assignment_group_id": a.get("assignment_group_id"),
        "unlock_at": a.get("unlock_at", ""),
        "due_at": a.get("due_at", ""),
        "lock_at": a.get("lock_at", ""),
        "points_possible": a.get("points_possible", ""),
        "published": a.get("published", False),
        "html_url": a.get("html_url", ""),
    }


async def list_assignments(
    client: CanvasClient,
    course_id: str,
) -> list[dict[str, Any]]:
    """Fetch all assignments for a course.

    Returns:
        List of assignment dicts with projected fields.
    """
    try:
        assignments = await client.get_paginated(
            f"/courses/{course_id}/assignments",
            params={"order_by": "due_at"},
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to list assignments for course {course_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    groups = await _get_assignment_group_lookup(client, course_id)
    return [
        {
            "id": a["id"],
            "name": a.get("name", ""),
            **_assignment_group_fields(a, groups),
            "unlock_at": a.get("unlock_at", ""),
            "due_at": a.get("due_at", ""),
            "lock_at": a.get("lock_at", ""),
            "points_possible": a.get("points_possible", ""),
            "published": a.get("published", False),
            "submission_types": ", ".join(a.get("submission_types", [])),
        }
        for a in assignments
    ]


async def get_assignment(
    client: CanvasClient,
    course_id: str,
    assignment_id: str,
) -> dict[str, Any]:
    """Fetch a single assignment with its rubric (if attached).

    Uses ``include[]=rubric,rubric_settings`` so the rubric is
    embedded in the response when one exists.
    """
    try:
        a = await client.request(
            "get",
            f"/courses/{course_id}/assignments/{assignment_id}",
            params={"include[]": ["rubric", "rubric_settings"]},
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to get assignment {assignment_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    groups = await _get_assignment_group_lookup(client, course_id)
    return {
        "id": a["id"],
        "name": a.get("name", ""),
        **_assignment_group_fields(a, groups),
        "description": _strip_html(a.get("description", "") or ""),
        "description_html": a.get("description", "") or "",
        "html_url": a.get("html_url", ""),
        "unlock_at": a.get("unlock_at", ""),
        "due_at": a.get("due_at", ""),
        "lock_at": a.get("lock_at", ""),
        "points_possible": a.get("points_possible", ""),
        "published": a.get("published", False),
        "submission_types": ", ".join(a.get("submission_types", [])),
        "rubric": a.get("rubric"),
        "rubric_settings": a.get("rubric_settings"),
    }


async def create_assignment(
    client: CanvasClient,
    course_id: str,
    name: str,
    *,
    points_possible: float | None = None,
    unlock_at: str | None = None,
    due_at: str | None = None,
    lock_at: str | None = None,
    submission_types: list[str] | None = None,
    published: bool = False,
    description: str | None = None,
    assignment_group_id: int | None = None,
) -> dict[str, Any]:
    """Create a new assignment in a course.

    ``description`` is HTML. ``assignment_group_id`` is validated against the
    course's groups first, because Canvas silently ignores unknown IDs.
    """
    if assignment_group_id is not None:
        await _require_group(client, course_id, assignment_group_id)
    payload: dict[str, Any] = {
        "name": name,
        "published": published,
    }
    if points_possible is not None:
        payload["points_possible"] = points_possible
    if unlock_at is not None:
        payload["unlock_at"] = unlock_at
    if due_at is not None:
        payload["due_at"] = due_at
    if lock_at is not None:
        payload["lock_at"] = lock_at
    if submission_types is not None:
        payload["submission_types"] = submission_types
    if description is not None:
        payload["description"] = description
    if assignment_group_id is not None:
        payload["assignment_group_id"] = assignment_group_id

    try:
        a = await client.request(
            "post",
            f"/courses/{course_id}/assignments",
            data={"assignment": payload},
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to create assignment: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return _project_written(a)


async def update_assignment(
    client: CanvasClient,
    course_id: str,
    assignment_id: str,
    *,
    clear_unlock_at: bool = False,
    clear_due_at: bool = False,
    clear_lock_at: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Update an assignment, preserving omitted fields and explicitly clearing dates."""
    payload = {k: v for k, v in kwargs.items() if v is not None}
    for field, clear in (
        ("unlock_at", clear_unlock_at),
        ("due_at", clear_due_at),
        ("lock_at", clear_lock_at),
    ):
        if clear:
            payload[field] = None
    if not payload:
        raise CanvasError("No fields to update.")
    if isinstance(payload.get("assignment_group_id"), int):
        await _require_group(client, course_id, payload["assignment_group_id"])

    try:
        a = await client.request(
            "put",
            f"/courses/{course_id}/assignments/{assignment_id}",
            data={"assignment": payload},
        )
    except httpx.HTTPStatusError as exc:
        raise CanvasError(
            f"Failed to update assignment {assignment_id}: {exc.response.text}",
            status_code=exc.response.status_code,
        ) from exc

    return _project_written(a)
