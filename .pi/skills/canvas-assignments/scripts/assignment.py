#!/usr/bin/env python3
"""Preview and idempotently create/update a Canvas assignment from Markdown.

Source: Markdown with optional TOML front matter between +++ lines:

  +++
  points = 20
  group = "Tareas"                      # name or numeric ID
  unlock = "2027-02-01T08:00:00-05:00"  # ISO 8601 with offset
  due = "2027-02-10T23:59:00-05:00"
  lock = "2027-02-12T23:59:00-05:00"
  types = ["online_text_entry"]         # Canvas submission types
  rubric = 555                          # rubric ID to attach (grading)
  publish = false
  +++

  # Assignment name

  Instructions in Markdown (become the HTML description).

Identity: <dir>/.canvas-assignments.jsonl maps each source to its Canvas
assignment ID. Logged assignments are updated in place; an unlogged source
whose name already exists in Canvas is refused unless --adopt ID.

Default is preview (reads Canvas only). --apply --confirm APPLY writes.
Requires dauber >= 0.1.17 (--description-file, --group, assignments groups).
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import NoReturn

HEADING_RE = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$")
TAG_RE = re.compile(r"<[^>]+>")
LEGACY_LOG = ".canvas-assignments.jsonl"
LOG_FILE = "assignments.jsonl"
SPEC_KEYS = {
    "points",
    "group",
    "unlock",
    "due",
    "lock",
    "types",
    "rubric",
    "publish",
    "name",
}
DATE_KEYS = (("unlock", "--unlock-at"), ("due", "--due"), ("lock", "--lock-at"))
CANVAS_DATE = {"unlock": "unlock_at", "due": "due_at", "lock": "lock_at"}


def fail(message: str) -> NoReturn:
    sys.stdout.flush()
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


# --------------------------------------------------------------------------- config


def load_config(start: Path) -> dict:
    merged: dict = {}
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    paths = [Path(xdg) / "dauber" / "config.toml"]
    for d in [start, *start.parents]:
        if (d / "dauber" / "config.toml").is_file():
            paths.append(d / "dauber" / "config.toml")
            break
    for p in paths:
        if p.is_file():
            try:
                with p.open("rb") as fh:
                    merged.update(tomllib.load(fh))
            except (OSError, tomllib.TOMLDecodeError) as exc:
                fail(f"cannot parse {p}: {exc}")
    return merged


# --------------------------------------------------------------------------- source


def parse_source(path: Path) -> tuple[dict, str, str]:
    """Return (spec, name, markdown body)."""
    if path.suffix.lower() not in (".md", ".markdown"):
        fail("source must be Markdown (.md)")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        fail(f"cannot read source: {exc}")

    spec: dict = {}
    if text.startswith("+++"):
        end = text.find("\n+++", 3)
        if end == -1:
            fail("front matter opened with +++ but never closed")
        try:
            spec = tomllib.loads(text[3:end])
        except tomllib.TOMLDecodeError as exc:
            fail(f"front matter is not valid TOML: {exc}")
        text = text[end + 4 :]
    unknown = set(spec) - SPEC_KEYS
    if unknown:
        fail(
            f"unknown front matter key(s): {', '.join(sorted(unknown))}; allowed: {', '.join(sorted(SPEC_KEYS))}"
        )

    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        fail("source has no content")
    heading = HEADING_RE.fullmatch(lines[first].strip())
    if heading:
        name = str(spec.get("name") or heading.group(1).strip())
        body = "\n".join(lines[first + 1 :]).strip()
    elif spec.get("name"):
        name, body = str(spec["name"]), text.strip()
    else:
        fail(
            "first line must be a heading (# Assignment name) or set name in front matter"
        )
    if not body:
        fail("assignment description is empty")
    validate_spec(spec)
    return spec, name, body + "\n"


def parse_iso(value: object, key: str) -> dt.datetime:
    try:
        when = dt.datetime.fromisoformat(str(value))
    except ValueError:
        fail(f"{key}: must be ISO 8601 (e.g. 2027-02-10T23:59:00-05:00)")
    if when.tzinfo is None:
        fail(f"{key}: needs a UTC offset (e.g. -05:00) so the time is unambiguous")
    return when


def validate_spec(spec: dict) -> None:
    if "points" in spec:
        pts = spec["points"]
        if isinstance(pts, bool) or not isinstance(pts, int | float) or pts < 0:
            fail("points must be a number >= 0")
    if "types" in spec and not (
        isinstance(spec["types"], list)
        and all(isinstance(t, str) for t in spec["types"])
    ):
        fail('types must be a list of strings, e.g. ["online_text_entry"]')
    if "rubric" in spec and not isinstance(spec["rubric"], int):
        fail("rubric must be a numeric rubric ID")
    dates = [(k, parse_iso(spec[k], k)) for k, _ in DATE_KEYS if k in spec]
    for (_, a), (_, b) in zip(dates, dates[1:]):
        if a > b:
            fail("dates must satisfy unlock <= due <= lock")


def render(markdown: str) -> str:
    pandoc = shutil.which("pandoc")
    if pandoc is None:
        fail("Pandoc not found; refusing to send raw Markdown")
    result = subprocess.run(
        [pandoc, "--from=gfm", "--to=html5", "--wrap=none"],
        input=markdown,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"Pandoc conversion failed: {result.stderr.strip() or 'unknown error'}")
    out = result.stdout.strip()
    if not out:
        fail("Pandoc produced empty HTML")
    return out + "\n"


def as_text(fragment: str) -> list[str]:
    fragment = re.sub(r"<link[^>]*>", "", fragment)
    fragment = re.sub(r"</(p|li|h\d|tr|div)>|<br\s*/?>", "\n", fragment, flags=re.I)
    text = htmllib.unescape(TAG_RE.sub("", fragment))
    return [line.strip() for line in text.splitlines() if line.strip()]


def local_time(value: str) -> str:
    when = dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    return f"{when:%Y-%m-%d %H:%M} {when.tzname()}"


# --------------------------------------------------------------------------- dauber


def _dauber() -> str:
    path = shutil.which("dauber")
    if path is None:
        fail("dauber not found on PATH")
    return path


def dauber_json(args: list[str], *, allow_fail: bool = False) -> object:
    with tempfile.NamedTemporaryFile("w+", suffix=".json", prefix="dauber-") as tmp:
        result = subprocess.run(
            [_dauber(), "--format", "json", *args],
            stdout=tmp,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            if allow_fail:
                return None
            last = (result.stderr.strip().splitlines() or ["unknown error"])[-1]
            fail(f"dauber {' '.join(args[:2])} failed: {last}")
        tmp.seek(0)
        try:
            return json.load(tmp)
        except json.JSONDecodeError:
            fail("dauber returned non-JSON output")


def write_with_description(args: list[str], html: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="dauber-assignment-") as tmpdir:
        body = Path(tmpdir) / "description.html"
        body.write_text(html, encoding="utf-8")
        data = dauber_json([*args, "--description-file", str(body)])
    return data if isinstance(data, dict) else {}


# --------------------------------------------------------------------------- planning


def resolve_group(spec: dict, groups: list[dict]) -> dict | None:
    if "group" not in spec:
        return None
    want = spec["group"]
    for g in groups:
        if isinstance(want, int) and g.get("id") == want:
            return g
        if (
            isinstance(want, str)
            and str(g.get("name", "")).casefold() == want.casefold()
        ):
            return g
    known = ", ".join(f"{g.get('name')} ({g.get('id')})" for g in groups)
    fail(f"assignment group {want!r} not found. Known groups: {known}")


def changes(
    spec: dict, name: str, group: dict | None, current: dict, html: str
) -> list[str]:
    """Human-readable field differences (empty = nothing to do)."""
    out: list[str] = []
    if str(current.get("name", "")) != name:
        out.append(f"name: {current.get('name')!r} → {name!r}")
    if "points" in spec and float(current.get("points_possible") or 0) != float(
        spec["points"]
    ):
        out.append(f"points: {current.get('points_possible')} → {spec['points']}")
    if group and current.get("assignment_group_id") != group["id"]:
        out.append(f"group: {current.get('assignment_group_id')} → {group['id']}")
    for key, _ in DATE_KEYS:
        if key in spec:
            remote = current.get(CANVAS_DATE[key])
            want = parse_iso(spec[key], key)
            have = (
                dt.datetime.fromisoformat(remote.replace("Z", "+00:00"))
                if remote
                else None
            )
            if have != want:
                out.append(f"{key}: {remote} → {spec[key]}")
    if "types" in spec:
        remote_types = {
            t.strip()
            for t in str(current.get("submission_types") or "").split(",")
            if t.strip()
        }
        if remote_types != set(spec["types"]):
            out.append(f"types: {sorted(remote_types)} → {sorted(spec['types'])}")
    if "publish" in spec and bool(current.get("published")) != bool(spec["publish"]):
        out.append(f"published: {current.get('published')} → {spec['publish']}")
    if html.strip() not in str(current.get("description_html") or ""):
        out.append("description: changed")
    return out


def rubric_attached(spec: dict, current: dict | None) -> bool:
    if "rubric" not in spec or current is None:
        return False
    settings = current.get("rubric_settings") or {}
    return bool(current.get("rubric")) and settings.get("id") == spec["rubric"]


# --------------------------------------------------------------------------- logs
# Audit logs live in <project>/dauber/logs/ (one file per skill). Records are
# keyed by the source path relative to the project root. A legacy log next to
# the source (pre-0.1.18) is merged in memory when reading and copied into the
# new log, once, on the first write.

LOG_DIR = Path("dauber") / "logs"


def find_root(start: Path) -> Path:
    """Project root: nearest ancestor with dauber/config.toml, else *start*."""
    for d in [start, *start.parents]:
        if (d / "dauber" / "config.toml").is_file():
            return d
    return start


def source_key(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def _legacy_records(root: Path, source: Path, legacy_name: str, current: list[dict]):
    """Return (marker, converted records) when an unmigrated legacy log exists."""
    legacy = source.parent / legacy_name
    if not legacy.is_file():
        return None, []
    marker_key = source_key(legacy, root)
    if any(r.get("migrated_from") == marker_key for r in current):
        return None, []
    converted = []
    for rec in _read_jsonl(legacy):
        rec = dict(rec)
        if "source" in rec:
            rec["source"] = source_key(source.parent / str(rec["source"]), root)
        converted.append(rec)
    marker = {
        "migrated_from": marker_key,
        "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    return marker, converted


def read_records(root: Path, name: str, source: Path, legacy_name: str) -> list[dict]:
    current = _read_jsonl(root / LOG_DIR / name)
    _, converted = _legacy_records(root, source, legacy_name, current)
    return converted + current


def append_record(
    root: Path, name: str, source: Path, legacy_name: str, record: dict
) -> Path:
    path = root / LOG_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    marker, converted = _legacy_records(root, source, legacy_name, _read_jsonl(path))
    with path.open("a", encoding="utf-8") as fh:
        if marker is not None:
            for rec in [marker, *converted]:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


# --------------------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("--course", help="course ID or code (default: config)")
    ap.add_argument(
        "--adopt", type=int, metavar="ID", help="manage an existing assignment"
    )
    ap.add_argument("--html-out", type=Path)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm", help="must be exactly APPLY")
    args = ap.parse_args()

    if args.apply and args.confirm != "APPLY":
        fail(
            "writing requires --apply --confirm APPLY (only after user approval of this preview)"
        )

    source = args.source.resolve()
    cfg = load_config(source.parent)
    course = args.course or (
        str(cfg["canvas_course_id"]) if "canvas_course_id" in cfg else None
    )
    if not course:
        fail("no course: pass --course or set canvas_course_id in dauber/config.toml")

    spec, name, body = parse_source(source)
    html = render(body)
    if args.html_out:
        args.html_out.write_text(html, encoding="utf-8")

    groups = dauber_json(["assignments", "groups", "--course", course])
    group = resolve_group(spec, groups if isinstance(groups, list) else [])

    root = find_root(source.parent)
    skey = source_key(source, root)
    logged = [
        r
        for r in read_records(root, LOG_FILE, source, LEGACY_LOG)
        if r.get("source") == skey and str(r.get("course")) == course
    ]
    target = args.adopt or (logged[-1].get("assignment_id") if logged else None)

    warnings: list[str] = []
    current: dict | None = None
    if target:
        current = dauber_json(
            ["assignments", "show", "--course", course, str(target)], allow_fail=True
        )  # type: ignore[assignment]
        if not isinstance(current, dict) or "id" not in current:
            if args.adopt:
                fail(f"--adopt: assignment {target} not found in course {course}")
            warnings.append(
                f"logged assignment {target} no longer exists; it will be re-created"
            )
            current = None
    else:
        existing = dauber_json(["assignments", "list", "--course", course])
        same = [
            a
            for a in (existing if isinstance(existing, list) else [])
            if str(a.get("name", "")).casefold() == name.casefold()
        ]
        if same:
            ids = ", ".join(str(a["id"]) for a in same)
            msg = f"Canvas already has an assignment named {name!r} (id {ids}) not created from this file"
            if args.apply:
                fail(
                    f"{msg}; re-run with --adopt {same[0]['id']} to manage it, or rename"
                )
            warnings.append(
                f"{msg}; pass --adopt ID to update it instead of creating a duplicate"
            )

    if "points" not in spec:
        warnings.append("no points set; Canvas defaults to 0")
    if "rubric" in spec:
        rubric = dauber_json(
            ["rubrics", "show", "--course", course, str(spec["rubric"])]
        )
        total = rubric.get("points_possible") if isinstance(rubric, dict) else None
        # Attaching a grading rubric sets the assignment's points to the rubric
        # total in Canvas (verified live 2026-12-03).
        if (
            total is not None
            and "points" in spec
            and float(total) != float(spec["points"])
        ):
            warnings.append(
                f"rubric {spec['rubric']} totals {total:g} points but the spec says "
                f"points = {spec['points']:g}; Canvas uses the rubric total for grading. "
                "Align them before applying"
            )
    if "due" not in spec:
        warnings.append("no due date set")

    if current is None:
        action, diffs = "CREATE", []
    else:
        diffs = changes(spec, name, group, current, html)
        action = f"UPDATE {current['id']}" if diffs else "NONE"
    attach = "rubric" in spec and not rubric_attached(spec, current)

    publish = bool(spec.get("publish", False))
    print("=== Canvas assignment preview ===")
    print(f"Source:   {source}")
    print(f"Course:   {course} ({cfg.get('course_code', '?')})")
    print(f"Action:   {action}")
    print(f"Name:     {name}")
    print(
        f"Group:    {group['name']} ({group['id']})"
        if group
        else "Group:    (Canvas default)"
    )
    print(f"Points:   {spec['points']}" if "points" in spec else "Points:   (not set)")
    for key, _ in DATE_KEYS:
        if key in spec:
            print(
                f"{key.capitalize() + ':':10}{spec[key]} ({local_time(str(spec[key]))})"
            )
    if "types" in spec:
        print(f"Types:    {', '.join(spec['types'])}")
    if "rubric" in spec:
        print(
            f"Rubric:   {spec['rubric']} ({'attach, used for grading' if attach else 'already attached'})"
        )
    print(
        f"State:    {'published (students can see it)' if publish else 'unpublished (draft)'}"
    )
    if diffs:
        print("--- changes ---")
        for d in diffs:
            print(f"  {d}")
        if "description: changed" in diffs:
            for line in list(
                difflib.unified_diff(
                    as_text(str(current.get("description_html") or "")),
                    as_text(html),
                    "canvas",
                    "local",
                    lineterm="",
                    n=1,
                )
            )[2:]:  # type: ignore[union-attr]
                print(line)
    elif current is None:
        print("--- description HTML ---")
        print(html, end="")
    print("=== End preview ===")
    for w in warnings:
        print(f"WARNING: {w}")

    if not args.apply:
        return

    cmd_opts: list[str] = []
    if "points" in spec:
        cmd_opts += ["--points", str(spec["points"])]
    for key, flag in DATE_KEYS:
        if key in spec:
            cmd_opts += [flag, str(spec[key])]
    if group:
        cmd_opts += ["--group", str(group["id"])]

    result: dict = dict(current or {})
    if action == "CREATE":
        cmd = ["assignments", "create", "--course", course, name, *cmd_opts]
        if "types" in spec:
            cmd += ["--types", ",".join(spec["types"])]
        if publish:
            cmd.append("--publish")
        result = write_with_description(cmd, html)
    elif action.startswith("UPDATE"):
        cmd = [
            "assignments",
            "update",
            "--course",
            course,
            str(current["id"]),
            "--name",
            name,
            *cmd_opts,
        ]  # type: ignore[index]
        if "publish" in spec:
            cmd.append("--publish" if publish else "--unpublish")
        if "types" in spec:
            cmd += ["--types", ",".join(spec["types"])]
        result = write_with_description(cmd, html)
    else:
        print("No changes to the assignment.")

    assignment_id = result.get("id") or (current or {}).get("id")
    if attach and assignment_id:
        dauber_json(
            [
                "rubrics",
                "attach",
                "--course",
                course,
                str(spec["rubric"]),
                str(assignment_id),
                "--use-for-grading",
            ]
        )
        print(f"Attached rubric {spec['rubric']} (used for grading).")

    adopted = bool(args.adopt) and not logged
    if action != "NONE" or attach or adopted:
        record = {
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": skey,
            "course": course,
            "action": "adopt"
            if adopted and action == "NONE"
            else action.split()[0].lower(),
            "assignment_id": assignment_id,
            "name": name,
            "sha": hashlib.sha256(f"{name}\n{html}".encode()).hexdigest()[:16],
            "rubric": spec.get("rubric"),
            "published": result.get("published"),
            "html_url": result.get("html_url"),
        }
        log_path = append_record(root, LOG_FILE, source, LEGACY_LOG, record)
        print(f"Logged to {log_path}")
    if result.get("html_url"):
        print(f"URL: {result['html_url']}")


if __name__ == "__main__":
    main()
