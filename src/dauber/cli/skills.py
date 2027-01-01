"""Install and inspect repo-local Agent Skills (`.agents/skills/`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from dauber import __version__
from dauber.cli._output import OutputFormat
from dauber.core import skills as sk

skills_app = typer.Typer(
    name="skills",
    help="Install dauber's agent skills into a course repo (Pi, Codex, Claude Code).",
)

_ACTION_LABELS = {
    "add": "add",
    "update": "update",
    "unchanged": "unchanged",
    "remove": "remove (dropped in this release)",
    "forget": "forget (dropped; already deleted)",
    "blocked-modified": "BLOCKED: edited locally (use --force to overwrite)",
    "blocked-unmanaged": "BLOCKED: exists but not installed by dauber (use --force)",
    "keep-modified": "BLOCKED: dropped in this release but edited locally (use --force to remove)",
}

_COMMIT_NOTE = (
    "Commit .agents/skills/ (and .claude/skills/ links) so clones get the same skills,\n"
    "or add them to .gitignore and run `dauber skills install` in each clone.\n"
    "Either way, dauber warns when the installed skills and dauber versions differ."
)


def _resolve_project(directory: Optional[Path]) -> Path:
    if directory is not None:
        if not directory.is_dir():
            typer.echo(f"Error: not a directory: {directory}", err=True)
            raise typer.Exit(1)
        return directory.resolve()
    root = sk.find_project_root(Path.cwd())
    if root is None:
        root = Path.cwd().resolve()
        typer.echo(
            f"Note: no dauber/config.toml or git repo found; using {root}", err=True
        )
    return root


def _source_root() -> Path:
    src = sk.bundled_skills_root()
    if not sk.skill_names(src):
        typer.echo(f"Error: no bundled skills found in {src}", err=True)
        raise typer.Exit(1)
    return src


@skills_app.command("install")
def skills_install(
    claude: bool = typer.Option(
        False,
        "--claude",
        help="Also link each skill into .claude/skills/ for Claude Code.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite or remove skills that were edited locally or not installed by dauber.",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show what would change; write nothing."
    ),
    directory: Optional[Path] = typer.Option(
        None,
        "--dir",
        help="Project root (default: nearest dauber/config.toml, else git root).",
    ),
) -> None:
    """Install or upgrade dauber's skills in the current course repo.

    Skills go to <project>/.agents/skills/, which Pi and Codex read. With
    --claude, each skill is also linked from <project>/.claude/skills/.
    Nothing is written outside the project. Skills you edited locally, and
    skills dauber did not install, are left alone unless --force is passed.
    """
    project = _resolve_project(directory)
    src = _source_root()
    if sk.is_source_tree(src, project):
        typer.echo(
            "Error: this is dauber's own skill source; install into a course repo.",
            err=True,
        )
        raise typer.Exit(1)
    plan = sk.plan_install(src, project, __version__, force=force)

    prev = plan.previous_version
    manifest_error = (sk.read_manifest(project) or {}).get("error")
    header = f"Skills: {project / sk.SKILLS_DIR}  (dauber {__version__}"
    if manifest_error:
        header += ", installed version unknown)"
    else:
        header += f", installed {prev})" if prev else ", new install)"
    typer.echo(header)
    for a in plan.changes:
        typer.echo(f"  {a.name:<24} {_ACTION_LABELS[a.action]}")
    unchanged = len(plan.actions) - len(plan.changes)
    if unchanged:
        typer.echo(f"  ({unchanged} unchanged)")

    if plan.blocked:
        typer.echo(
            f"\n{len(plan.blocked)} skill(s) blocked; nothing written.", err=True
        )
        if manifest_error:
            typer.echo(
                f"Cause: {manifest_error}\n"
                "dauber cannot tell its own skills from edited ones. Restore the "
                "manifest (e.g. from git), or\nrerun with --force to reinstall; that "
                "overwrites local edits to dauber skills. Add --claude\nif this repo "
                "uses Claude links.",
                err=True,
            )
        raise typer.Exit(0 if dry_run else 1)
    if dry_run:
        typer.echo("\nDry run; nothing written.")
        return

    links = sk.apply_install(plan, claude)
    claude = claude or plan.claude_links
    n = sum(1 for a in plan.actions if a.action in {"add", "update"})
    if plan.changes:
        typer.echo(f"\n{n} skill(s) written; manifest {sk.manifest_path(project)}")
    else:
        typer.echo("\nSkills are up to date.")
    if links["unlinked"]:
        typer.echo(f"Removed Claude links: {', '.join(links['unlinked'])}")
    if claude and links["linked"]:
        typer.echo(f"Claude links created: {len(links['linked'])}")
    if claude:
        for name in links["conflict"]:
            typer.echo(
                f"  Not linked: .claude/skills/{name} exists and is not dauber's link",
                err=True,
            )
    legacy = sk.legacy_copies(project, set(sk.skill_names(src)), Path.home())
    if legacy:
        typer.echo("\nOlder copies of dauber skills found (remove them):", err=True)
        for p in legacy:
            typer.echo(f"  {p}", err=True)
    if prev is None:
        typer.echo("\n" + _COMMIT_NOTE)


@skills_app.command("status")
def skills_status(
    ctx: typer.Context,
    directory: Optional[Path] = typer.Option(
        None,
        "--dir",
        help="Project root (default: nearest dauber/config.toml, else git root).",
    ),
) -> None:
    """Compare the repo's installed skills with this version of dauber."""
    project = _resolve_project(directory)
    src = _source_root()
    report = sk.skill_status(src, project, __version__)
    names = set(sk.skill_names(src)) | set(sk.RETIRED_SKILLS)
    report["legacy_copies"] = sk.legacy_copies(project, names, Path.home())

    fmt = (ctx.obj or {}).get("format")
    if fmt == OutputFormat.JSON:
        print(json.dumps(report, indent=2))
        return

    installed = report["installed_version"] or "(not installed)"
    typer.echo(f"Project:   {report['project']}")
    typer.echo(f"dauber:    {report['dauber_version']}")
    typer.echo(f"Installed: {installed}")
    if report["manifest_error"]:
        typer.echo(f"Warning:   {report['manifest_error']}", err=True)
    for name, entry in report["skills"].items():
        extra = f"  claude: {entry['claude']}" if "claude" in entry else ""
        typer.echo(f"  {name:<24} {entry['state']}{extra}")
    for p in report["legacy_copies"]:
        typer.echo(f"  legacy copy: {p}")
    states = {e["state"] for e in report["skills"].values()}
    if report["installed_version"] is None:
        typer.echo("\nRun `dauber skills install` to install the skills here.")
    elif states & {"outdated", "not-installed", "dropped", "gone"}:
        typer.echo("\nRun `dauber skills install` to update.")
