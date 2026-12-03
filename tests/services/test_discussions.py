"""Tests for dauber.services.discussions."""

from unittest.mock import AsyncMock

import httpx
import pytest

from dauber.core.client import CanvasClient
from dauber.services import CanvasError
from dauber.services.discussions import (
    _strip_html,
    create_discussion,
    get_discussion,
    list_discussions,
    update_discussion,
)


@pytest.fixture()
def client():
    return AsyncMock(spec=CanvasClient)


# -- _strip_html --


def test_strip_html_basic():
    assert _strip_html("<p>Hello <b>world</b></p>") == "Hello world"


def test_strip_html_empty():
    assert _strip_html("") == ""
    assert _strip_html(None) == ""


def test_strip_html_no_tags():
    assert _strip_html("plain text") == "plain text"


# -- list_discussions --


async def test_list_discussions(client):
    client.get_paginated.return_value = [
        {
            "id": 1,
            "title": "Introductions",
            "published": True,
            "posted_at": "2026-01-15T10:00:00Z",
            "is_announcement": False,
        },
        {
            "id": 2,
            "title": "Week 1 Discussion",
            "published": False,
            "posted_at": None,
            "is_announcement": False,
        },
    ]

    result = await list_discussions(client, "1")
    assert len(result) == 2
    assert result[0]["title"] == "Introductions"
    assert result[1]["published"] is False


async def test_list_discussions_announcements(client):
    client.get_paginated.return_value = [
        {
            "id": 3,
            "title": "Welcome!",
            "published": True,
            "posted_at": "2026-01-10T10:00:00Z",
            "is_announcement": True,
        },
    ]

    result = await list_discussions(client, "1", only_announcements=True)
    assert len(result) == 1
    assert result[0]["is_announcement"] is True

    call_params = client.get_paginated.call_args.kwargs["params"]
    assert call_params["only_announcements"] is True


async def test_list_discussions_empty(client):
    client.get_paginated.return_value = []
    result = await list_discussions(client, "1")
    assert result == []


async def test_list_discussions_http_error(client):
    client.get_paginated.side_effect = httpx.HTTPStatusError(
        "error",
        request=httpx.Request(
            "GET",
            "https://canvas.test/api/v1/courses/1/discussion_topics",
        ),
        response=httpx.Response(403, text="forbidden"),
    )
    with pytest.raises(CanvasError) as exc_info:
        await list_discussions(client, "1")
    assert exc_info.value.status_code == 403


# -- get_discussion --


async def test_get_discussion(client):
    client.request.return_value = {
        "id": 1,
        "title": "Introductions",
        "message": "<p>Please introduce yourself.</p>",
        "published": True,
        "posted_at": "2026-01-15T10:00:00Z",
        "is_announcement": False,
        "pinned": True,
        "discussion_type": "threaded",
    }

    result = await get_discussion(client, "1", "1")
    assert result["title"] == "Introductions"
    assert result["message"] == "Please introduce yourself."
    assert result["pinned"] is True
    assert result["discussion_type"] == "threaded"


async def test_get_discussion_null_message(client):
    client.request.return_value = {
        "id": 1,
        "title": "Empty",
        "message": None,
        "published": False,
        "posted_at": "",
        "is_announcement": False,
        "pinned": False,
        "discussion_type": "",
    }

    result = await get_discussion(client, "1", "1")
    assert result["message"] == ""


async def test_get_discussion_http_error(client):
    client.request.side_effect = httpx.HTTPStatusError(
        "error",
        request=httpx.Request(
            "GET",
            "https://canvas.test/api/v1/courses/1/discussion_topics/999",
        ),
        response=httpx.Response(404, text="not found"),
    )
    with pytest.raises(CanvasError) as exc_info:
        await get_discussion(client, "1", "999")
    assert exc_info.value.status_code == 404


# -- create_discussion --


async def test_create_discussion(client):
    client.request.return_value = {
        "id": 5,
        "title": "New Topic",
        "published": False,
        "is_announcement": False,
    }

    result = await create_discussion(client, "1", "New Topic", "Let's discuss.")
    assert result["id"] == 5
    assert result["title"] == "New Topic"

    call_data = client.request.call_args.kwargs["data"]
    assert call_data["title"] == "New Topic"
    assert call_data["message"] == "Let's discuss."


async def test_create_discussion_announcement(client):
    client.request.return_value = {
        "id": 6,
        "title": "Alert",
        "published": True,
        "is_announcement": True,
    }

    result = await create_discussion(
        client,
        "1",
        "Alert",
        "Important!",
        is_announcement=True,
        published=True,
    )
    assert result["is_announcement"] is True

    call_data = client.request.call_args.kwargs["data"]
    assert call_data["is_announcement"] is True


async def test_create_discussion_http_error(client):
    client.request.side_effect = httpx.HTTPStatusError(
        "error",
        request=httpx.Request(
            "POST",
            "https://canvas.test/api/v1/courses/1/discussion_topics",
        ),
        response=httpx.Response(422, text="invalid"),
    )
    with pytest.raises(CanvasError) as exc_info:
        await create_discussion(client, "1", "Bad")
    assert exc_info.value.status_code == 422


# -- update_discussion --


async def test_update_discussion(client):
    client.request.return_value = {
        "id": 1,
        "title": "Updated",
        "published": True,
        "is_announcement": False,
    }

    result = await update_discussion(client, "1", "1", title="Updated")
    assert result["title"] == "Updated"

    call_data = client.request.call_args.kwargs["data"]
    assert "title" in call_data


async def test_update_discussion_filters_none(client):
    client.request.return_value = {
        "id": 1,
        "title": "Same",
        "published": True,
        "is_announcement": False,
    }

    await update_discussion(client, "1", "1", title="Same", message=None)
    call_data = client.request.call_args.kwargs["data"]
    assert "title" in call_data
    assert "message" not in call_data


async def test_update_discussion_no_fields():
    client = AsyncMock(spec=CanvasClient)
    with pytest.raises(CanvasError, match="No fields to update"):
        await update_discussion(client, "1", "1")


# -- v0.1.17: scheduling, locking, richer projections --

_FULL_TOPIC = {
    "id": 7,
    "title": "Week 2",
    "message": "<p>Hola <strong>clase</strong></p>",
    "published": True,
    "posted_at": None,
    "delayed_post_at": "2030-01-08T13:00:00Z",
    "lock_at": "2030-01-15T13:00:00Z",
    "pinned": True,
    "is_announcement": True,
    "discussion_type": "side_comment",
    "html_url": "https://canvas.test/courses/1/discussion_topics/7",
}


async def test_get_discussion_includes_message_html_and_schedule(client):
    client.request.return_value = _FULL_TOPIC
    result = await get_discussion(client, "1", "7")
    assert result["message"] == "Hola clase"
    assert result["message_html"] == "<p>Hola <strong>clase</strong></p>"
    assert result["delayed_post_at"] == "2030-01-08T13:00:00Z"
    assert result["lock_at"] == "2030-01-15T13:00:00Z"
    assert result["html_url"].endswith("/discussion_topics/7")


async def test_get_discussion_null_message_html(client):
    client.request.return_value = {"id": 1, "message": None}
    result = await get_discussion(client, "1", "1")
    assert result["message_html"] == ""


async def test_list_discussions_projects_schedule_fields(client):
    client.get_paginated.return_value = [_FULL_TOPIC]
    [row] = await list_discussions(client, "1", only_announcements=True)
    assert row["delayed_post_at"] == "2030-01-08T13:00:00Z"
    assert row["lock_at"] == "2030-01-15T13:00:00Z"
    assert row["pinned"] is True
    assert row["html_url"].endswith("/7")
    assert "message" not in row


async def test_create_discussion_sends_schedule_and_projects(client):
    client.request.return_value = _FULL_TOPIC
    result = await create_discussion(
        client,
        "1",
        "Week 2",
        "<p>x</p>",
        is_announcement=True,
        published=True,
        delayed_post_at="2030-01-08T08:00:00-05:00",
        lock_at="2030-01-15T08:00:00-05:00",
    )
    sent = client.request.call_args.kwargs["data"]
    assert sent["delayed_post_at"] == "2030-01-08T08:00:00-05:00"
    assert sent["lock_at"] == "2030-01-15T08:00:00-05:00"
    for key in ("delayed_post_at", "lock_at", "pinned", "html_url", "posted_at"):
        assert key in result


async def test_create_discussion_omits_unset_schedule(client):
    client.request.return_value = _FULL_TOPIC
    await create_discussion(client, "1", "T", "m")
    sent = client.request.call_args.kwargs["data"]
    assert "delayed_post_at" not in sent
    assert "lock_at" not in sent


async def test_update_discussion_clear_flags_send_null(client):
    client.request.return_value = _FULL_TOPIC  # GET (published) then PUT
    await update_discussion(
        client, "1", "7", clear_delayed_post_at=True, clear_lock_at=True
    )
    sent = client.request.call_args.kwargs["data"]
    assert sent == {"delayed_post_at": None, "lock_at": None, "published": True}


async def test_update_discussion_projects_schedule(client):
    client.request.return_value = _FULL_TOPIC
    result = await update_discussion(client, "1", "7", lock_at="2030-01-15T13:00:00Z")
    assert result["lock_at"] == "2030-01-15T13:00:00Z"
    assert result["html_url"].endswith("/7")


async def test_clear_delayed_post_preserves_draft_state(client):
    """Canvas publishes a draft when delayed_post_at is cleared (verified live
    2026-12-03, sandbox 23788). Resend the current published state."""
    client.request.side_effect = [
        {**_FULL_TOPIC, "published": False},  # GET current
        {**_FULL_TOPIC, "published": False, "delayed_post_at": None},  # PUT
    ]
    await update_discussion(client, "1", "7", clear_delayed_post_at=True)
    get_call, put_call = client.request.call_args_list
    assert get_call.args[0] == "get"
    assert put_call.kwargs["data"] == {"delayed_post_at": None, "published": False}


async def test_clear_delayed_post_explicit_publish_skips_lookup(client):
    client.request.return_value = _FULL_TOPIC
    await update_discussion(
        client, "1", "7", clear_delayed_post_at=True, published=True
    )
    assert client.request.call_count == 1
    sent = client.request.call_args.kwargs["data"]
    assert sent == {"published": True, "delayed_post_at": None}


async def test_any_date_edit_preserves_draft_state(client):
    """Setting lock_at on a draft also publishes it in Canvas (verified live)."""
    client.request.side_effect = [
        {**_FULL_TOPIC, "published": False},
        {**_FULL_TOPIC, "published": False},
    ]
    await update_discussion(client, "1", "7", lock_at="2030-01-01T00:00:00Z")
    sent = client.request.call_args_list[1].kwargs["data"]
    assert sent == {"lock_at": "2030-01-01T00:00:00Z", "published": False}


async def test_non_date_edit_skips_lookup(client):
    client.request.return_value = _FULL_TOPIC
    await update_discussion(client, "1", "7", title="x")
    assert client.request.call_count == 1
