#!/usr/bin/env python3
"""Preview and optionally publish a Markdown Canvas announcement via dauber.

Source file: <dir>/YYYY-MM-DD-brief-name.md, first nonblank line an ATX heading
(becomes the title), body below it (GitHub-Flavored Markdown).

Default mode is preview only: no Canvas calls. With --check-remote, lists
existing announcements (read-only) to flag duplicates. With
--publish --confirm PUBLISH, posts the announcement and appends an audit
record to <dir>/.canvas-announcements.jsonl.

--post-at schedules the announcement: Canvas keeps it hidden and notifies
students at that time. Pass an ISO 8601 datetime with offset, or
"filename@HH:MM" to use the date in the filename at local time.

Usage:
  announcement.py SOURCE.md [--course ID] [--html-out FILE] [--check-remote]
                  [--post-at WHEN] [--lock-at ISO]
  announcement.py SOURCE.md --publish --confirm PUBLISH [--allow-duplicate]
                  [--post-at WHEN] [--lock-at ISO] [--pinned]

Requires dauber >= 0.1.17 (--message-file, --delayed-post-at).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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

FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
HEADING_RE = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$")
LOCAL_IMAGE_RE = re.compile(r"!\[[^\]]*\]\((?!https?://)([^)\s]+)")
LEGACY_LOG = ".canvas-announcements.jsonl"
LOG_FILE = "announcements.jsonl"
FILENAME_AT_RE = re.compile(r"^filename@(\d{1,2}):(\d{2})$")


def fail(message: str) -> NoReturn:
    sys.stdout.flush()
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


# --------------------------------------------------------------------------- config


def load_config(start: Path) -> dict:
    """Merge global then local dauber config (local wins). Walks up from *start*."""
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


def parse_source(path: Path) -> tuple[str, str, str]:
    """Return (date, title, markdown body)."""
    if path.suffix.lower() != ".md":
        fail("source must be a Markdown file")

    match = FILENAME_RE.fullmatch(path.name)
    if not match:
        fail("filename must match YYYY-MM-DD-brief-name.md (lowercase, hyphens)")
    try:
        dt.date.fromisoformat(match.group(1))
    except ValueError:
        fail("filename contains invalid date")

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        fail(f"cannot read source: {exc}")

    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        fail("source is empty")

    heading = HEADING_RE.fullmatch(lines[first].strip())
    if not heading:
        fail(
            "first nonblank line must be an ATX heading, such as ## Announcement title"
        )

    title = heading.group(1).strip()
    body = "\n".join(lines[:first] + lines[first + 1 :]).strip()
    if not body:
        fail("announcement body is empty")
    return match.group(1), title, body + "\n"


def render(body: str) -> str:
    pandoc = shutil.which("pandoc")
    if pandoc is None:
        fail("Pandoc not found; refusing to send raw Markdown")

    result = subprocess.run(
        [pandoc, "--from=gfm", "--to=html5", "--wrap=none"],
        input=body,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"Pandoc conversion failed: {result.stderr.strip() or 'unknown error'}")
    html = result.stdout.strip()
    if not html:
        fail("Pandoc produced empty HTML")
    return html + "\n"


def digest(title: str, html: str) -> str:
    return hashlib.sha256(f"{title}\n{html}".encode()).hexdigest()[:16]


# --------------------------------------------------------------------------- schedule


def parse_when(value: str, option: str, file_date: str) -> dt.datetime:
    """Parse an ISO 8601 datetime with offset, or filename@HH:MM (local time)."""
    m = FILENAME_AT_RE.fullmatch(value)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if hour > 23 or minute > 59:
            fail(f"{option}: invalid time in {value!r}")
        naive = dt.datetime.combine(
            dt.date.fromisoformat(file_date), dt.time(hour, minute)
        )
        return naive.astimezone()  # local zone, with offset
    try:
        when = dt.datetime.fromisoformat(value)
    except ValueError:
        fail(
            f"{option} must be ISO 8601 (e.g. 2026-12-09T08:00:00-05:00) or filename@HH:MM"
        )
    if when.tzinfo is None:
        fail(f"{option} needs a UTC offset (e.g. -05:00) so the time is unambiguous")
    return when


def check_schedule(post_at: dt.datetime | None, lock_at: dt.datetime | None) -> None:
    now = dt.datetime.now().astimezone()
    if post_at is not None and post_at <= now:
        fail("--post-at is in the past; omit it to post immediately")
    if lock_at is not None and lock_at <= (post_at or now):
        fail("--lock-at must be after the posting time")


def fmt_local(when: dt.datetime) -> str:
    local = when.astimezone()
    return f"{local:%Y-%m-%d %H:%M} {local.tzname()} ({when.isoformat()})"


# --------------------------------------------------------------------------- canvas


def dauber_json(args: list[str]) -> object:
    """Run a read-only dauber command, capturing JSON via a temp file."""
    dauber = shutil.which("dauber")
    if dauber is None:
        fail("dauber not found on PATH")
    with tempfile.NamedTemporaryFile("w+", suffix=".json", prefix="dauber-") as tmp:
        result = subprocess.run(
            [dauber, "--format", "json", *args],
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


def remote_duplicates(course: str, title: str) -> list[dict]:
    data = dauber_json(["discussions", "list", "--announcements", "--course", course])
    if not isinstance(data, list):
        return []
    norm = title.casefold().strip()
    return [a for a in data if str(a.get("title", "")).casefold().strip() == norm]


# --------------------------------------------------------------------------- output


def print_preview(
    source: Path,
    course: str,
    cfg: dict,
    date: str,
    title: str,
    html: str,
    warnings: list[str],
    post_at: dt.datetime | None = None,
    lock_at: dt.datetime | None = None,
) -> None:
    print("=== Canvas announcement preview ===")
    print(f"Source:   {source}")
    print(f"Course:   {course} ({cfg.get('course_code', '?')})")
    print(f"Language: {cfg.get('feedback_language') or '(not set)'}")
    print(f"Dated:    {date}")
    print(
        f"Posts:    {fmt_local(post_at)} – scheduled; students notified then"
        if post_at
        else "Posts:    immediately on publish (students notified)"
    )
    if lock_at:
        print(f"Locks:    {fmt_local(lock_at)}")
    print(f"Title:    {title}")
    print("--- HTML body ---")
    print(html, end="")
    print("=== End preview ===")
    for w in warnings:
        print(f"WARNING: {w}")


def publish(
    course: str,
    title: str,
    html: str,
    pinned: bool,
    post_at: dt.datetime | None,
    lock_at: dt.datetime | None,
) -> dict:
    dauber = shutil.which("dauber")
    if dauber is None:
        fail("dauber not found on PATH")
    with tempfile.TemporaryDirectory(prefix="dauber-announcement-") as tmpdir:
        body_file = Path(tmpdir) / "body.html"
        body_file.write_text(html, encoding="utf-8")
        command = [
            dauber, "--format", "json", "discussions", "create",
            "--course", course, title,
            "--message-file", str(body_file),
            "--announcement", "--publish",
        ]  # fmt: skip
        if post_at:
            command += ["--delayed-post-at", post_at.isoformat()]
        if lock_at:
            command += ["--lock-at", lock_at.isoformat()]
        if pinned:
            command.append("--pinned")
        result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        last = (result.stderr.strip().splitlines() or ["unknown error"])[-1]
        print(result.stdout, end="")
        fail(f"publish failed: {last}")
    print(result.stdout, end="")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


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
    ap.add_argument("source", type=Path, help="dated Markdown source")
    ap.add_argument(
        "--course", help="Canvas course code or ID (default: config canvas_course_id)"
    )
    ap.add_argument("--html-out", type=Path, help="also write generated HTML here")
    ap.add_argument(
        "--check-remote",
        action="store_true",
        help="read-only duplicate check on Canvas",
    )
    ap.add_argument(
        "--publish",
        action="store_true",
        help="post to Canvas (requires --confirm PUBLISH)",
    )
    ap.add_argument("--confirm", help="must be exactly PUBLISH")
    ap.add_argument("--pinned", action="store_true", help="pin the announcement")
    ap.add_argument(
        "--post-at",
        help="schedule: ISO 8601 with offset, or filename@HH:MM (local time)",
    )
    ap.add_argument(
        "--lock-at", help="close replies at this time (ISO 8601 with offset)"
    )
    ap.add_argument(
        "--allow-duplicate", action="store_true", help="publish even if already posted"
    )
    args = ap.parse_args()

    if args.publish and args.confirm != "PUBLISH":
        fail(
            "publishing requires --confirm PUBLISH (only after user approval of this preview)"
        )

    source = args.source.resolve()
    cfg = load_config(source.parent)
    course = args.course or (
        str(cfg["canvas_course_id"]) if "canvas_course_id" in cfg else None
    )
    if not course:
        fail("no course: pass --course or set canvas_course_id in dauber/config.toml")

    date, title, body = parse_source(source)
    post_at = parse_when(args.post_at, "--post-at", date) if args.post_at else None
    lock_at = parse_when(args.lock_at, "--lock-at", date) if args.lock_at else None
    check_schedule(post_at, lock_at)
    html = render(body)
    if args.html_out:
        try:
            args.html_out.write_text(html, encoding="utf-8")
        except OSError as exc:
            fail(f"cannot write HTML output: {exc}")

    warnings: list[str] = []
    for img in LOCAL_IMAGE_RE.findall(body):
        warnings.append(f"local image will not upload: {img}")
    if date < dt.date.today().isoformat():
        warnings.append(f"source is dated {date}, before today")
    if post_at and post_at.astimezone().date().isoformat() != date:
        warnings.append(f"--post-at date differs from the filename date {date}")

    root = find_root(source.parent)
    skey = source_key(source, root)
    sha = digest(title, html)
    prior = [
        r
        for r in read_records(root, LOG_FILE, source, LEGACY_LOG)
        if r.get("source") == skey
    ]
    if prior:
        last = prior[-1]
        same = "identical content" if last.get("sha") == sha else "different content"
        warnings.append(
            f"already published from this file on {last.get('published_at')} "
            f"(id {last.get('id')}, {same})"
        )

    dupes: list[dict] = []
    if args.check_remote or args.publish:
        dupes = remote_duplicates(course, title)
        for d in dupes:
            # Canvas sets posted_at at creation even for delayed posts, so a
            # delayed_post_at takes precedence (verified live 2026-12-03).
            when = (
                f"scheduled {d['delayed_post_at']}"
                if d.get("delayed_post_at")
                else f"posted {d['posted_at']}"
                if d.get("posted_at")
                else "posted unknown"
            )
            warnings.append(
                f"Canvas already has an announcement with this title "
                f"(id {d.get('id')}, {when})"
            )

    print_preview(source, course, cfg, date, title, html, warnings, post_at, lock_at)

    if not args.publish:
        return

    if (dupes or prior) and not args.allow_duplicate:
        fail(
            "possible duplicate; re-run with --allow-duplicate only if the user confirms"
        )

    if post_at:
        print(f"Scheduling announcement for {fmt_local(post_at)}...")
    else:
        print("Publishing live announcement (students are notified)...")
    response = publish(course, title, html, args.pinned, post_at, lock_at)

    record = {
        "published_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": skey,
        "course": course,
        "title": title,
        "sha": sha,
        "id": response.get("id"),
        "published": response.get("published"),
        "post_at": response.get("delayed_post_at"),
        "lock_at": response.get("lock_at"),
        "html_url": response.get("html_url"),
    }
    log_path = append_record(root, LOG_FILE, source, LEGACY_LOG, record)
    print(f"Logged to {log_path}")


if __name__ == "__main__":
    main()
