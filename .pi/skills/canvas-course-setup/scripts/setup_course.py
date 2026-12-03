#!/usr/bin/env python3
"""Set up a course repo for dauber: pick course, write config, harden .gitignore.

Subcommands:
  courses [--match TEXT] [--all]       list candidate Canvas courses (read-only)
  plan    --course ID [--set K=V ...]  show what apply would do (read-only)
  apply   --course ID [--set K=V ...] --confirm WRITE
                                       write dauber/config.toml (via dauber
                                       config init --no-input) and add
                                       .gitignore entries for student data
  links   --course ID [--file PATH]    report Canvas links in _variables.yaml
                                       that point to a different course (local)

Canvas is only read. Writes are local files in the project. Credentials are
never read or written here; see the `dauber` skill.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

GITIGNORE_MARKER = "# dauber (canvas-course-setup): keep student data out of git"
GITIGNORE_ENTRIES = (
    ".claude/assessments/",
    "dauber/assessments/",
    "_evaluaciones/entregas/",
    "**/rosters/",
    "**/*roster*.csv",
    "**/*gradebook*.csv",
    "_data/canvas/*submissions*.json",
    "dauber/logs/gradebook/",
)
CREDENTIAL_KEYS = {"canvas_api_key_command", "canvas_base_url"}
TERM_RE = re.compile(r"^(Spring|Summer|Fall|Winter)\s+(\d{4})$", re.IGNORECASE)
COURSE_URL_RE = re.compile(r"https?://[^\s'\"]+/courses/(\d+)[^\s'\"]*")


def fail(message: str) -> NoReturn:
    sys.stdout.flush()
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


# --------------------------------------------------------------------------- dauber


def _dauber() -> str:
    path = shutil.which("dauber")
    if path is None:
        fail("dauber not found on PATH")
    return path


def dauber_json(args: list[str]) -> object:
    """Run a read-only dauber command, capturing JSON via a temp file."""
    with tempfile.NamedTemporaryFile("w+", suffix=".json", prefix="dauber-") as tmp:
        result = subprocess.run(
            [_dauber(), "--format", "json", *args],
            stdout=tmp,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            last = (result.stderr.strip().splitlines() or ["unknown error"])[-1]
            fail(f"dauber {' '.join(args[:2])} failed: {last}")
        tmp.seek(0)
        try:
            return json.load(tmp)
        except json.JSONDecodeError:
            fail("dauber returned non-JSON output")


# --------------------------------------------------------------------------- logic


def parse_sets(pairs: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        key = key.strip()
        if not sep or not key:
            fail(f"--set expects KEY=VALUE, got {pair!r}")
        if key in CREDENTIAL_KEYS:
            fail(
                f"{key} belongs in the global config; ask the user to run `dauber config global`"
            )
        out[key] = value
    return out


def derive(course: dict, listed: dict | None) -> dict[str, str]:
    """Config values derivable from Canvas."""
    values = {
        "canvas_course_id": str(course["id"]),
        "course_code": str(course.get("course_code") or ""),
        "course_title": str(course.get("name") or ""),
    }
    term = (listed or {}).get("term") or ""
    m = TERM_RE.match(term.strip())
    if m:
        values["term"] = m.group(1).capitalize()
        values["year"] = m.group(2)
    return {k: v for k, v in values.items() if v}


def summarize(course_id: str) -> dict:
    enrollments = dauber_json(["courses", "enrollments", "--course", course_id])
    assignments = dauber_json(["assignments", "list", "--course", course_id])
    modules = dauber_json(["modules", "list", "--course", course_id])
    counts = {"StudentEnrollment": 0, "TeacherEnrollment": 0, "TaEnrollment": 0}
    test_students = 0
    for e in enrollments if isinstance(enrollments, list) else []:
        # dauber >= 0.1.17 lists every role per user; older versions only "role".
        user_roles = e.get("roles") or [e.get("role")]
        for role in set(user_roles):
            if role in counts:
                counts[role] += 1
        if "StudentViewEnrollment" in user_roles:
            test_students += 1
    assignments = assignments if isinstance(assignments, list) else []
    return {
        "students": counts["StudentEnrollment"],
        "test_students": test_students,
        "teachers": counts["TeacherEnrollment"],
        "tas": counts["TaEnrollment"],
        "assignments": len(assignments),
        "published": sum(1 for a in assignments if a.get("published")),
        "modules": len(modules) if isinstance(modules, list) else 0,
    }


def gitignore_missing(root: Path) -> list[str]:
    path = root / ".gitignore"
    present = set()
    if path.is_file():
        present = {
            line.strip() for line in path.read_text(encoding="utf-8").splitlines()
        }
    return [e for e in GITIGNORE_ENTRIES if e not in present]


def toml_line(key: str, value: str) -> str:
    if key in ("canvas_course_id", "year") and value.isdigit():
        return f"{key} = {value}"
    if key in ("anonymize", "language_learning"):
        return f"{key} = {value.strip().lower() in ('true', 'yes', 'y', '1')}".lower()
    return f"{key} = {json.dumps(value, ensure_ascii=False)}"


def build(args: argparse.Namespace) -> tuple[dict[str, str], dict, Path]:
    sets = parse_sets(args.set)
    course = dauber_json(["courses", "show", "--course", args.course])
    if not isinstance(course, dict) or "id" not in course:
        fail(f"course {args.course} not found")
    listed = None
    courses = dauber_json(["courses", "list", "--concluded"])
    if isinstance(courses, list):
        listed = next(
            (c for c in courses if str(c.get("id")) == str(course["id"])), None
        )
    values = {**derive(course, listed), **sets}
    return values, course, Path(args.base).resolve()


def print_plan(
    values: dict[str, str], summary: dict, root: Path, missing: list[str]
) -> None:
    print(f"Project:  {root}")
    print("dauber/config.toml (local; existing keys not listed here are kept):")
    for key, value in values.items():
        print(f"  {toml_line(key, value)}")
    print("Canvas (read-only):")
    print(
        f"  Students: {summary['students']}  Teachers: {summary['teachers']}  "
        f"TAs: {summary['tas']}  Test student: {summary['test_students']}"
    )
    print(f"  Assignments: {summary['assignments']} ({summary['published']} published)")
    print(f"  Modules: {summary['modules']}")
    if missing:
        print(".gitignore additions:")
        for entry in missing:
            print(f"  + {entry}")
    else:
        print(".gitignore: already covers student-data paths")


# --------------------------------------------------------------------------- commands


def cmd_courses(args: argparse.Namespace) -> None:
    cmd = ["courses", "list"] + (["--concluded"] if args.all else [])
    courses = dauber_json(cmd)
    if not isinstance(courses, list):
        fail("unexpected courses output")
    needle = (args.match or "").casefold()
    rows = [
        c for c in courses
        if not needle or needle in f"{c.get('course_code')} {c.get('name')} {c.get('term')}".casefold()
    ]  # fmt: skip
    for c in rows:
        print(
            f"{c.get('id')!s:>8}  {c.get('course_code', '')!s:<20}  "
            f"{c.get('term', '')!s:<14}  {c.get('total_students', '')!s:>4}  {c.get('name', '')}"
        )
    print(f"{len(rows)} course(s)")


def cmd_plan(args: argparse.Namespace, *, write: bool) -> None:
    if write and args.confirm != "WRITE":
        fail("apply requires --confirm WRITE (only after the user approved the plan)")
    values, course, root = build(args)
    summary = summarize(str(course["id"]))
    missing = gitignore_missing(root)
    if not write:
        print("=== DRY RUN: canvas-course-setup ===")
        print_plan(values, summary, root, missing)
        print(
            "Nothing written. Re-run with `apply ... --confirm WRITE` after approval."
        )
        return

    print("=== APPLY: canvas-course-setup ===")
    print_plan(values, summary, root, missing)
    command = [_dauber(), "config", "init", "--base", str(root), "--no-input"]
    for key, value in values.items():
        command += ["--set", f"{key}={value}"]
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        last = (result.stderr.strip().splitlines() or ["unknown error"])[-1]
        fail(f"dauber config init failed: {last}")

    changed = ["config"]
    if missing:
        path = root / ".gitignore"
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        block = ""
        if existing and not existing.endswith("\n"):
            block += "\n"
        if GITIGNORE_MARKER not in existing:
            block += ("\n" if existing else "") + GITIGNORE_MARKER + "\n"
        block += "".join(f"{e}\n" for e in missing)
        path.write_text(existing + block, encoding="utf-8")
        changed.append("gitignore")

    log = root / "dauber" / "logs" / "setup.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    legacy = root / "dauber" / "setup-log.jsonl"  # pre-0.1.18 location
    if legacy.is_file() and not log.exists():
        legacy.rename(log)
    record = {
        "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "course": course["id"],
        "course_code": values.get("course_code"),
        "changed": changed,
        "gitignore_added": missing,
    }
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Wrote dauber/config.toml; changed: {', '.join(changed)}. Logged to {log}")


def cmd_links(args: argparse.Namespace) -> None:
    path = Path(args.base).resolve() / args.file
    if not path.is_file():
        print(f"{args.file}: not found; nothing to check")
        return
    stale: list[tuple[int, str, str]] = []
    total = 0
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        for m in COURSE_URL_RE.finditer(line):
            total += 1
            if m.group(1) != str(args.course):
                stale.append((n, m.group(1), m.group(0)))
    print(
        f"{args.file}: {total} Canvas course link(s); {len(stale)} link(s) point to other courses"
    )
    for n, cid, url in stale:
        print(f"  line {n}: course {cid}: {url}")
    if stale:
        print(
            "Update these by hand or with the user; IDs of items differ between course copies."
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("courses", help="list candidate courses (read-only)")
    p.add_argument("--match", help="filter by code, name, or term")
    p.add_argument("--all", action="store_true", help="include concluded courses")

    for name in ("plan", "apply"):
        p = sub.add_parser(name)
        p.add_argument("--course", required=True, help="Canvas course ID or code")
        p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
        p.add_argument("--base", default=".", help="project root (default: cwd)")
        if name == "apply":
            p.add_argument("--confirm", help="must be exactly WRITE")

    p = sub.add_parser("links", help="find Canvas links to other courses")
    p.add_argument("--course", required=True)
    p.add_argument("--file", default="_variables.yaml")
    p.add_argument("--base", default=".")

    args = ap.parse_args()
    if args.cmd == "courses":
        cmd_courses(args)
    elif args.cmd == "plan":
        cmd_plan(args, write=False)
    elif args.cmd == "apply":
        cmd_plan(args, write=True)
    else:
        cmd_links(args)


if __name__ == "__main__":
    main()
