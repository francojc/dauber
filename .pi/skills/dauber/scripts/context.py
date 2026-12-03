#!/usr/bin/env python3
"""Print a read-only preflight summary for dauber work in the current project.

Reports merged course config (local ./dauber/config.toml over global
$XDG_CONFIG_HOME/dauber/config.toml), whether Canvas credentials are present
(never their values), and whether required tools are on PATH.

Usage:
  python3 context.py [--base DIR] [--json] [--require pandoc ...]

Exit codes: 0 ready, 1 something required is missing.
Never calls Canvas. Never prints secrets.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

# Keys skills rely on. Values are not secret.
COURSE_KEYS = [
    "canvas_course_id",
    "course_code",
    "course_title",
    "term",
    "year",
    "level",
    "feedback_language",
    "formality",
    "language_learning",
    "language_level",
    "anonymize",
    "name",
    "institution",
]


def read_toml(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        print(f"warning: cannot parse {path}: {exc}", file=sys.stderr)
        return {}


def find_local_config(base: Path) -> Path | None:
    """Walk up from *base* to the first directory containing dauber/config.toml."""
    for d in [base, *base.parents]:
        candidate = d / "dauber" / "config.toml"
        if candidate.is_file():
            return candidate
    return None


def global_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "dauber" / "config.toml"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", type=Path, default=Path.cwd())
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument(
        "--require",
        action="append",
        default=[],
        metavar="TOOL",
        help="extra executable that must be on PATH (repeatable), e.g. pandoc",
    )
    args = ap.parse_args()

    base = args.base.resolve()
    local_path = find_local_config(base)
    global_path = global_config_path()
    local_cfg = read_toml(local_path) if local_path else {}
    global_cfg = read_toml(global_path)

    course: dict[str, dict] = {}
    for key in COURSE_KEYS:
        if key in local_cfg:
            course[key] = {"value": local_cfg[key], "source": "local"}
        elif key in global_cfg:
            course[key] = {"value": global_cfg[key], "source": "global"}

    project_root = local_path.parent.parent if local_path else None
    env_helpers = []
    if project_root:
        env_helpers = sorted(
            str(p.relative_to(project_root))
            for p in project_root.rglob("_env.sh")
            if ".git" not in p.parts and "_site" not in p.parts
        )[:5]

    tools = {t: bool(shutil.which(t)) for t in ["dauber", *args.require]}
    # Mirrors dauber.core.credentials: env first, then global config only.
    # The key command is reported, never run.
    if os.environ.get("CANVAS_API_KEY"):
        key_source = "env"
    elif os.environ.get("CANVAS_API_KEY_COMMAND"):
        key_source = "command (env CANVAS_API_KEY_COMMAND)"
    elif global_cfg.get("canvas_api_key_command"):
        key_source = "command (global config)"
    else:
        key_source = None
    if os.environ.get("CANVAS_BASE_URL"):
        base_url, base_source = os.environ["CANVAS_BASE_URL"], "env"
    elif global_cfg.get("canvas_base_url"):
        base_url, base_source = str(global_cfg["canvas_base_url"]), "global config"
    else:
        base_url, base_source = None, None

    problems = []
    if not tools["dauber"]:
        problems.append("dauber not on PATH")
    for t in args.require:
        if not tools[t]:
            problems.append(f"{t} not on PATH")
    if "canvas_course_id" not in course:
        problems.append(
            "no canvas_course_id (run `dauber config init` or pass --course)"
        )
    if not key_source:
        problems.append(
            "no Canvas API key source (CANVAS_API_KEY env or "
            "canvas_api_key_command in global config)"
        )
    if not base_url:
        problems.append(
            "no Canvas base URL (CANVAS_BASE_URL env or canvas_base_url "
            "in global config)"
        )
    for field in ("canvas_api_key_command", "canvas_base_url"):
        if local_cfg.get(field):
            problems.append(f"{field} in local config is ignored by dauber")

    # Audit logs: dauber/logs/ in the project root. Warn (never fail) when
    # grade logs exist but git would track them.
    logs_dir = project_root / "dauber" / "logs" if project_root else None
    warnings: list[str] = []
    gradebook_dir = logs_dir / "gradebook" if logs_dir else None
    if gradebook_dir and gradebook_dir.is_dir() and shutil.which("git"):
        probe = subprocess.run(
            [
                "git",
                "-C",
                str(project_root),
                "check-ignore",
                "-q",
                "dauber/logs/gradebook/x.jsonl",
            ],
            capture_output=True,
            check=False,
        )
        if probe.returncode == 1:  # inside a repo, not ignored
            warnings.append(
                "dauber/logs/gradebook/ holds grade logs but is not gitignored; "
                "add `dauber/logs/gradebook/` to .gitignore (canvas-course-setup does this)"
            )

    report = {
        "project_root": str(project_root) if project_root else None,
        "local_config": str(local_path) if local_path else None,
        "global_config": str(global_path) if global_path.is_file() else None,
        "course": {k: v["value"] for k, v in course.items()},
        "sources": {k: v["source"] for k, v in course.items()},
        "credentials": {
            "api_key": key_source or "missing",
            "base_url": f"{base_url} [{base_source}]" if base_url else "missing",
        },
        "logs_dir": str(logs_dir) if logs_dir else None,
        "warnings": warnings,
        "env_helpers": env_helpers,
        "tools": tools,
        "problems": problems,
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    else:
        print("=== dauber context ===")
        print(
            f"Project root:  {report['project_root'] or '(no ./dauber/config.toml found)'}"
        )
        print(f"Local config:  {report['local_config'] or '-'}")
        print(f"Global config: {report['global_config'] or '-'}")
        print("Course:")
        for k, v in course.items():
            print(f"  {k:<18} {v['value']!s:<40} [{v['source']}]")
        print("Credentials:")
        for k, v in report["credentials"].items():
            print(f"  {k:<18} {v}")
        if env_helpers:
            print("Env helpers (fallback; source in the same command as dauber):")
            for h in env_helpers:
                print(f"  {h}")
        if logs_dir:
            print(
                f"Audit logs:    {logs_dir}{'' if logs_dir.is_dir() else ' (not created yet)'}"
            )
        print("Tools:")
        for k, v in tools.items():
            print(f"  {k:<18} {'ok' if v else 'MISSING'}")
        for w in warnings:
            print(f"WARNING: {w}")
        if problems:
            print("Problems:")
            for p in problems:
                print(f"  - {p}")
        else:
            print("Ready.")

    hard = [p for p in problems if "is ignored" not in p]
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main())
