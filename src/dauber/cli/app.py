"""Main Typer app and global options for dauber."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Optional

import typer

from dauber import __version__
from dauber.cli._context import DauberContext, get_context
from dauber.cli._output import OutputFormat

from dauber.cli.assessments import assess_app
from dauber.cli.assignments import assignments_app
from dauber.cli.commands import commands_app
from dauber.cli.config import config_app
from dauber.cli.courses import courses_app
from dauber.cli.discussions import discussions_app
from dauber.cli.grading import grading_app
from dauber.cli.modules import modules_app
from dauber.cli.pages import pages_app
from dauber.cli.quizzes import quizzes_app
from dauber.cli.rubrics import rubrics_app
from dauber.cli.skills import skills_app

app = typer.Typer(
    name="dauber",
    help="Canvas LMS CLI — manage courses, assignments, grading, "
    "and content from the terminal.",
)
app.add_typer(config_app)
app.add_typer(skills_app)
app.add_typer(commands_app)
app.add_typer(courses_app)
app.add_typer(modules_app)
app.add_typer(pages_app)
app.add_typer(assignments_app)
app.add_typer(discussions_app)
app.add_typer(rubrics_app)
app.add_typer(assess_app)
app.add_typer(grading_app)
app.add_typer(quizzes_app)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"dauber {__version__}")
        raise typer.Exit()


def _test_callback(value: bool) -> None:
    if value:

        async def _run_test() -> tuple[bool, str]:
            ctx = DauberContext()
            try:
                return await ctx.client.test_connection()
            finally:
                await ctx.close()

        try:
            ok, msg = asyncio.run(_run_test())
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1)
        typer.echo(msg)
        raise typer.Exit(0 if ok else 1)


def _config_callback(value: bool) -> None:
    if value:
        ctx = DauberContext()
        try:
            cfg = ctx.config
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1)
        token = cfg.canvas_api_key
        masked = f"{token[:4]}...{token[-4:]}" if len(token) > 8 else "***"
        typer.echo(f"url:     {cfg.canvas_base_url}")
        typer.echo(f"token:   {masked}")
        typer.echo(f"timeout: {cfg.api_timeout}s")
        raise typer.Exit()


# Commands that manage skills or config themselves; no stale-skill notice.
_NO_SKILL_CHECK = {"skills", "commands", "config"}


def _skill_check(ctx: typer.Context) -> None:
    """Print stale-skill notices to stderr (stdout stays clean for JSON)."""
    if ctx.resilient_parsing or ctx.invoked_subcommand in _NO_SKILL_CHECK:
        return
    if any(a in ("--help", "-h") for a in sys.argv[1:]):
        return
    try:
        from dauber.core.skills import stale_warnings

        for line in stale_warnings(Path.cwd(), __version__):
            typer.echo(line, err=True)
    except Exception:  # a notice must never break a command
        pass


@app.callback()
def callback(
    ctx: typer.Context,
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
    fmt: str = typer.Option(
        "table",
        "--format",
        "-f",
        help="Output format: table, json, or plain.",
    ),
    test: Optional[bool] = typer.Option(
        None,
        "--test",
        callback=_test_callback,
        is_eager=True,
        help="Test Canvas API connection.",
    ),
    config: Optional[bool] = typer.Option(
        None,
        "--config",
        callback=_config_callback,
        is_eager=True,
        help="Show current configuration.",
    ),
) -> None:
    """Global options for dauber."""
    ctx.ensure_object(dict)
    ctx.obj["format"] = OutputFormat(fmt)
    _skill_check(ctx)
    _ = get_context(ctx.obj)  # initialize DauberContext on ctx.obj


def main() -> None:
    app()
