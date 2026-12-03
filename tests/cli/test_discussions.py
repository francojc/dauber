"""Tests for dauber.cli.discussions."""

import re

from unittest.mock import AsyncMock, patch

from click import unstyle
from typer.testing import CliRunner

from dauber.cli.app import app
from dauber.services import CanvasError

runner = CliRunner()


def _err_text(output: str) -> str:
    """Strip ANSI and Rich box borders, collapse whitespace (CI forces color)."""
    text = re.sub(r"[│╭╮╰╯─]", " ", unstyle(output))
    return " ".join(text.split())


MOCK_DISCUSSIONS = [
    {
        "id": 1,
        "title": "Introductions",
        "published": True,
        "posted_at": "2026-01-15T10:00:00Z",
        "is_announcement": False,
    },
]

MOCK_DISCUSSION_DETAIL = {
    "id": 1,
    "title": "Introductions",
    "message": "Please introduce yourself.",
    "published": True,
    "posted_at": "2026-01-15T10:00:00Z",
    "is_announcement": False,
    "pinned": False,
    "discussion_type": "threaded",
}

MOCK_CREATED = {
    "id": 5,
    "title": "New Topic",
    "published": False,
    "is_announcement": False,
}

MOCK_UPDATED = {
    "id": 1,
    "title": "Updated",
    "published": True,
    "is_announcement": False,
}


def _patch_context():
    mock_ctx = AsyncMock()
    mock_ctx.client = AsyncMock()
    mock_ctx.cache = AsyncMock()
    mock_ctx.cache.resolve = AsyncMock(return_value="1")
    mock_ctx.close = AsyncMock()
    return patch(
        "dauber.cli.discussions.get_context",
        return_value=mock_ctx,
    )


# -- discussions list --


@patch("dauber.cli.discussions.list_discussions", new_callable=AsyncMock)
def test_discussions_list(mock_list):
    mock_list.return_value = MOCK_DISCUSSIONS
    with _patch_context():
        result = runner.invoke(app, ["discussions", "list", "--course", "IS505"])
    assert result.exit_code == 0
    assert "Introductions" in result.output


@patch("dauber.cli.discussions.list_discussions", new_callable=AsyncMock)
def test_discussions_list_json(mock_list):
    mock_list.return_value = MOCK_DISCUSSIONS
    with _patch_context():
        result = runner.invoke(
            app,
            ["--format", "json", "discussions", "list", "--course", "IS505"],
        )
    assert result.exit_code == 0
    assert '"Introductions"' in result.output


@patch("dauber.cli.discussions.list_discussions", new_callable=AsyncMock)
def test_discussions_list_announcements(mock_list):
    mock_list.return_value = MOCK_DISCUSSIONS
    with _patch_context():
        result = runner.invoke(
            app,
            ["discussions", "list", "--course", "IS505", "--announcements"],
        )
    assert result.exit_code == 0
    mock_list.assert_called_once()


@patch("dauber.cli.discussions.list_discussions", new_callable=AsyncMock)
def test_discussions_list_error(mock_list):
    mock_list.side_effect = CanvasError("forbidden", status_code=403)
    with _patch_context():
        result = runner.invoke(app, ["discussions", "list", "--course", "IS505"])
    assert result.exit_code == 1
    assert "forbidden" in result.output


# -- discussions show --


@patch("dauber.cli.discussions.get_discussion", new_callable=AsyncMock)
def test_discussions_show(mock_get):
    mock_get.return_value = MOCK_DISCUSSION_DETAIL
    with _patch_context():
        result = runner.invoke(app, ["discussions", "show", "--course", "IS505", "1"])
    assert result.exit_code == 0
    assert "Introdu" in result.output


@patch("dauber.cli.discussions.get_discussion", new_callable=AsyncMock)
def test_discussions_show_error(mock_get):
    mock_get.side_effect = CanvasError("not found", status_code=404)
    with _patch_context():
        result = runner.invoke(app, ["discussions", "show", "--course", "IS505", "999"])
    assert result.exit_code == 1
    assert "not found" in result.output


# -- discussions create --


@patch("dauber.cli.discussions.create_discussion", new_callable=AsyncMock)
def test_discussions_create(mock_create):
    mock_create.return_value = MOCK_CREATED
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "--course",
                "IS505",
                "New Topic",
                "--message",
                "Hello",
            ],
        )
    assert result.exit_code == 0
    assert "New Topic" in result.output


@patch("dauber.cli.discussions.create_discussion", new_callable=AsyncMock)
def test_discussions_create_announcement(mock_create):
    mock_create.return_value = {**MOCK_CREATED, "is_announcement": True}
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "--course",
                "IS505",
                "Alert",
                "--announcement",
                "--publish",
            ],
        )
    assert result.exit_code == 0


@patch("dauber.cli.discussions.create_discussion", new_callable=AsyncMock)
def test_discussions_create_error(mock_create):
    mock_create.side_effect = CanvasError("invalid", status_code=422)
    with _patch_context():
        result = runner.invoke(
            app, ["discussions", "create", "--course", "IS505", "Bad"]
        )
    assert result.exit_code == 1
    assert "invalid" in result.output


# -- discussions update --


@patch("dauber.cli.discussions.update_discussion", new_callable=AsyncMock)
def test_discussions_update(mock_update):
    mock_update.return_value = MOCK_UPDATED
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "update",
                "--course",
                "IS505",
                "1",
                "--title",
                "Updated",
            ],
        )
    assert result.exit_code == 0
    assert "Updated" in result.output


# -- v0.1.17: --message-file, scheduling, locking --


@patch("dauber.cli.discussions.create_discussion", new_callable=AsyncMock)
def test_create_message_file_utf8(mock_create, tmp_path):
    body = tmp_path / "body.html"
    body.write_text('<p>¡Hola, "clase"! $HOME `x`</p>\n', encoding="utf-8")
    mock_create.return_value = MOCK_CREATED
    with _patch_context():
        result = runner.invoke(
            app,
            ["discussions", "create", "-c", "1", "T", "--message-file", str(body)],
        )
    assert result.exit_code == 0, result.output
    args = mock_create.call_args
    assert args.args[3] == '<p>¡Hola, "clase"! $HOME `x`</p>\n'


def test_create_message_and_message_file_conflict(tmp_path):
    body = tmp_path / "b.html"
    body.write_text("x", encoding="utf-8")
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "-c",
                "1",
                "T",
                "--message",
                "a",
                "--message-file",
                str(body),
            ],
        )
    assert result.exit_code == 2
    assert "--message-file" in _err_text(result.output)


def test_create_message_file_missing(tmp_path):
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "-c",
                "1",
                "T",
                "--message-file",
                str(tmp_path / "nope.html"),
            ],
        )
    assert result.exit_code == 2


@patch("dauber.cli.discussions.create_discussion", new_callable=AsyncMock)
def test_create_schedule_options_passed(mock_create):
    mock_create.return_value = MOCK_CREATED
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "-c",
                "1",
                "T",
                "--announcement",
                "--publish",
                "--delayed-post-at",
                "2030-01-08T08:00:00-05:00",
                "--lock-at",
                "2030-01-15T08:00:00-05:00",
            ],
        )
    assert result.exit_code == 0, result.output
    kw = mock_create.call_args.kwargs
    assert kw["delayed_post_at"] == "2030-01-08T08:00:00-05:00"
    assert kw["lock_at"] == "2030-01-15T08:00:00-05:00"


def test_create_schedule_rejects_bad_iso():
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "-c",
                "1",
                "T",
                "--delayed-post-at",
                "next tuesday",
            ],
        )
    assert result.exit_code == 2
    assert "ISO 8601" in _err_text(result.output)


def test_create_schedule_rejects_lock_before_post():
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "create",
                "-c",
                "1",
                "T",
                "--delayed-post-at",
                "2030-01-15T00:00:00Z",
                "--lock-at",
                "2030-01-08T00:00:00Z",
            ],
        )
    assert result.exit_code == 2
    assert "--delayed-post-at <= --lock-at" in _err_text(result.output)


@patch("dauber.cli.discussions.update_discussion", new_callable=AsyncMock)
def test_update_message_file_and_clear_flags(mock_update, tmp_path):
    body = tmp_path / "b.html"
    body.write_text("<p>nuevo</p>", encoding="utf-8")
    mock_update.return_value = MOCK_UPDATED
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "update",
                "-c",
                "1",
                "7",
                "--message-file",
                str(body),
                "--clear-delayed-post-at",
                "--clear-lock-at",
            ],
        )
    assert result.exit_code == 0, result.output
    kw = mock_update.call_args.kwargs
    assert kw["message"] == "<p>nuevo</p>"
    assert kw["clear_delayed_post_at"] is True
    assert kw["clear_lock_at"] is True


def test_update_set_and_clear_conflict():
    with _patch_context():
        result = runner.invoke(
            app,
            [
                "discussions",
                "update",
                "-c",
                "1",
                "7",
                "--lock-at",
                "2030-01-01T00:00:00Z",
                "--clear-lock-at",
            ],
        )
    assert result.exit_code == 2
    assert "--clear-lock-at" in _err_text(result.output)


@patch("dauber.cli.discussions.list_discussions", new_callable=AsyncMock)
def test_list_table_shows_schedule_columns(mock_list):
    mock_list.return_value = [
        {
            **MOCK_DISCUSSIONS[0],
            "delayed_post_at": "2030-01-08T13:00:00Z",
            "lock_at": None,
            "pinned": False,
            "html_url": "u",
        },
    ]
    with _patch_context():
        result = runner.invoke(
            app, ["--format", "csv", "discussions", "list", "-c", "1"]
        )
    assert result.exit_code == 0
    header = result.output.splitlines()[0]
    assert "delayed_post_at" in header
    assert "lock_at" in header
