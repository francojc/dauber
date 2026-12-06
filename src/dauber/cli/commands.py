"""Deprecated: `dauber commands install` (use `dauber skills install`).

Kept for one release (v0.1.19) so scripts and muscle memory get a pointer
instead of an unknown-command error. Removed in v0.2.0.
"""

from __future__ import annotations

import typer

from dauber.cli.skills import skills_install

commands_app = typer.Typer(
    name="commands",
    help="Deprecated – use `dauber skills install`.",
    hidden=True,
)

_DEPRECATED = (
    "`dauber commands install` is deprecated and will be removed in v0.2.0; "
    "use `dauber skills install`."
)

_NO_GLOBAL = (
    "dauber no longer installs skills into your home folder (it conflicts with\n"
    "dotfile-managed harness configs). Run `dauber skills install` inside a course\n"
    "repo: skills go to .agents/skills/ (Pi, Codex); add --claude for Claude Code."
)


@commands_app.command("install", hidden=True)
def commands_install(
    overwrite: bool = typer.Option(False, "--overwrite", help="Maps to --force."),
    local: bool = typer.Option(False, "--local", help="Removed."),
    pi: bool = typer.Option(False, "--pi", help="Maps to `skills install`."),
    global_: bool = typer.Option(False, "--global", help="Removed."),
) -> None:
    """Deprecated alias for `dauber skills install`."""
    typer.echo(_DEPRECATED, err=True)
    if global_ or not pi:
        # Default and --local targeted Claude slash commands, which are retired;
        # --global targeted the home folder. Neither has a direct successor.
        typer.echo(_NO_GLOBAL, err=True)
        raise typer.Exit(1)
    skills_install(claude=False, force=overwrite, dry_run=False, directory=None)
