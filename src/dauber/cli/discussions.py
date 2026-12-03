"""Discussions CLI sub-app — list, show, create, and update."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from dateutil.parser import isoparse

from dauber.cli._async import async_command
from dauber.cli._config_defaults import resolve_course
from dauber.cli._context import get_context
from dauber.cli._output import format_output
from dauber.services import CanvasError
from dauber.services.discussions import (
    create_discussion,
    get_discussion,
    list_discussions,
    update_discussion,
)

discussions_app = typer.Typer(
    name="discussions", help="Manage Canvas discussion topics."
)

# Table columns; JSON output carries every projected field.
_LIST_HEADERS = ["id", "title", "posted_at", "delayed_post_at", "lock_at", "published"]


def _resolve_message(message: str | None, message_file: Path | None) -> str | None:
    """Return the body from --message or --message-file (UTF-8, verbatim)."""
    if message_file is None:
        return message
    if message is not None:
        raise typer.BadParameter("Use either --message or --message-file, not both.")
    try:
        return message_file.read_text(encoding="utf-8")
    except OSError as exc:
        raise typer.BadParameter(
            f"--message-file: cannot read {message_file}: {exc.strerror}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise typer.BadParameter(
            f"--message-file: {message_file} is not valid UTF-8."
        ) from exc


def _validate_schedule(delayed_post_at: str | None, lock_at: str | None) -> None:
    """Validate ISO 8601 schedule options and their ordering."""
    parsed = {}
    for name, value in (("delayed-post-at", delayed_post_at), ("lock-at", lock_at)):
        if value is None:
            continue
        try:
            parsed[name] = isoparse(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise typer.BadParameter(
                f"--{name} must be an ISO 8601 date or datetime."
            ) from exc
    if len(parsed) == 2:
        try:
            if parsed["delayed-post-at"] > parsed["lock-at"]:
                raise typer.BadParameter(
                    "Schedule must satisfy --delayed-post-at <= --lock-at."
                )
        except TypeError as exc:
            raise typer.BadParameter(
                "Schedule dates must consistently include or omit timezone offsets."
            ) from exc


def _validate_clear(
    delayed_post_at: str | None,
    lock_at: str | None,
    clear_delayed_post_at: bool,
    clear_lock_at: bool,
) -> None:
    for option, value, clear_option, clear in (
        (
            "--delayed-post-at",
            delayed_post_at,
            "--clear-delayed-post-at",
            clear_delayed_post_at,
        ),
        ("--lock-at", lock_at, "--clear-lock-at", clear_lock_at),
    ):
        if value is not None and clear:
            raise typer.BadParameter(f"{option} cannot be used with {clear_option}.")


_MESSAGE_FILE_HELP = (
    "Read the body (HTML) from a UTF-8 file. Avoids shell quoting for long bodies."
)
_DELAYED_HELP = (
    "Hide until this time, then post (ISO 8601 with offset, "
    "e.g. 2026-12-09T08:00:00-05:00)."
)
_LOCK_HELP = "Lock (close to replies) at this time (ISO 8601)."


@discussions_app.command("list")
@async_command
async def discussions_list(
    ctx: typer.Context,
    course: Optional[str] = typer.Option(
        None, "--course", "-c", help="Course code or numeric ID. Falls back to config."
    ),
    announcements: bool = typer.Option(
        False, "--announcements", help="Show only announcements."
    ),
) -> None:
    """List all discussion topics for a course."""
    course = resolve_course(course)
    ectx = get_context(ctx.obj)
    fmt = ctx.obj["format"]
    try:
        course_id = await ectx.cache.resolve(course)
        data = await list_discussions(
            ectx.client,
            course_id,
            only_announcements=announcements,
        )
    except CanvasError as exc:
        typer.echo(exc.message, err=True)
        raise typer.Exit(1)
    finally:
        await ectx.close()
    format_output(data, fmt, headers=_LIST_HEADERS)


@discussions_app.command("show")
@async_command
async def discussions_show(
    ctx: typer.Context,
    course: Optional[str] = typer.Option(
        None, "--course", "-c", help="Course code or numeric ID. Falls back to config."
    ),
    topic_id: str = typer.Argument(help="Discussion topic ID."),
) -> None:
    """Show details for a single discussion topic."""
    course = resolve_course(course)
    ectx = get_context(ctx.obj)
    fmt = ctx.obj["format"]
    try:
        course_id = await ectx.cache.resolve(course)
        data = await get_discussion(ectx.client, course_id, topic_id)
    except CanvasError as exc:
        typer.echo(exc.message, err=True)
        raise typer.Exit(1)
    finally:
        await ectx.close()
    format_output(data, fmt)


@discussions_app.command("create")
@async_command
async def discussions_create(
    ctx: typer.Context,
    course: Optional[str] = typer.Option(
        None, "--course", "-c", help="Course code or numeric ID. Falls back to config."
    ),
    title: str = typer.Argument(help="Discussion title."),
    message: Optional[str] = typer.Option(
        None, "--message", help="Discussion body (HTML)."
    ),
    message_file: Optional[Path] = typer.Option(
        None, "--message-file", help=_MESSAGE_FILE_HELP
    ),
    announcement: bool = typer.Option(
        False, "--announcement", help="Create as announcement."
    ),
    publish: bool = typer.Option(False, "--publish", help="Publish immediately."),
    pinned: bool = typer.Option(False, "--pinned", help="Pin the topic."),
    delayed_post_at: Optional[str] = typer.Option(
        None, "--delayed-post-at", help=_DELAYED_HELP
    ),
    lock_at: Optional[str] = typer.Option(None, "--lock-at", help=_LOCK_HELP),
) -> None:
    """Create a new discussion topic."""
    body = _resolve_message(message, message_file) or ""
    _validate_schedule(delayed_post_at, lock_at)
    course = resolve_course(course)
    ectx = get_context(ctx.obj)
    fmt = ctx.obj["format"]
    try:
        course_id = await ectx.cache.resolve(course)
        data = await create_discussion(
            ectx.client,
            course_id,
            title,
            body,
            is_announcement=announcement,
            published=publish,
            pinned=pinned,
            delayed_post_at=delayed_post_at,
            lock_at=lock_at,
        )
    except CanvasError as exc:
        typer.echo(exc.message, err=True)
        raise typer.Exit(1)
    finally:
        await ectx.close()
    format_output(data, fmt)


@discussions_app.command("update")
@async_command
async def discussions_update(
    ctx: typer.Context,
    course: Optional[str] = typer.Option(
        None, "--course", "-c", help="Course code or numeric ID. Falls back to config."
    ),
    topic_id: str = typer.Argument(help="Discussion topic ID."),
    title: Optional[str] = typer.Option(None, "--title", help="New title."),
    message: Optional[str] = typer.Option(
        None, "--message", help="New message body (HTML)."
    ),
    message_file: Optional[Path] = typer.Option(
        None, "--message-file", help=_MESSAGE_FILE_HELP
    ),
    publish: Optional[bool] = typer.Option(
        None, "--publish/--unpublish", help="Publish or unpublish."
    ),
    pinned: Optional[bool] = typer.Option(None, "--pin/--unpin", help="Pin or unpin."),
    delayed_post_at: Optional[str] = typer.Option(
        None, "--delayed-post-at", help=_DELAYED_HELP
    ),
    lock_at: Optional[str] = typer.Option(None, "--lock-at", help=_LOCK_HELP),
    clear_delayed_post_at: bool = typer.Option(
        False, "--clear-delayed-post-at", help="Remove the scheduled post time."
    ),
    clear_lock_at: bool = typer.Option(
        False, "--clear-lock-at", help="Remove the lock time."
    ),
) -> None:
    """Update an existing discussion topic."""
    body = _resolve_message(message, message_file)
    _validate_schedule(delayed_post_at, lock_at)
    _validate_clear(delayed_post_at, lock_at, clear_delayed_post_at, clear_lock_at)
    course = resolve_course(course)
    ectx = get_context(ctx.obj)
    fmt = ctx.obj["format"]
    try:
        course_id = await ectx.cache.resolve(course)
        data = await update_discussion(
            ectx.client,
            course_id,
            topic_id,
            title=title,
            message=body,
            published=publish,
            pinned=pinned,
            delayed_post_at=delayed_post_at,
            lock_at=lock_at,
            clear_delayed_post_at=clear_delayed_post_at,
            clear_lock_at=clear_lock_at,
        )
    except CanvasError as exc:
        typer.echo(exc.message, err=True)
        raise typer.Exit(1)
    finally:
        await ectx.close()
    format_output(data, fmt)
