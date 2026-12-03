#!/usr/bin/env python3
"""Preview and idempotently create/update a Canvas page from a local file.

Source: Markdown (.md, converted with Pandoc) or HTML (.html, sent as-is).
Markdown title = first ATX heading (removed from the body); otherwise --title.

Identity: the audit log <dir>/.canvas-pages.jsonl maps each source file to a
Canvas page_id and slug. A logged page is updated in place, never duplicated.
An unlogged page whose title already exists in Canvas is refused unless the
user passes --adopt SLUG.

Default is preview only (reads Canvas, writes nothing). --apply --confirm APPLY
creates or updates the page (unpublished unless --publish) and, with
--module ID, adds it to that module once.

Usage:
  page.py SOURCE [--title T] [--course ID] [--publish] [--module ID]
                 [--adopt SLUG] [--html-out FILE]
  page.py SOURCE ... --apply --confirm APPLY

Requires dauber >= 0.1.17 (--body-file, body_html).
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
LOCAL_IMAGE_RE = re.compile(
    r"(?:!\[[^\]]*\]\(|<img[^>]+src=[\"'])(?!https?://)([^)\"'\s]+)"
)
TAG_RE = re.compile(r"<[^>]+>")
LOG_NAME = ".canvas-pages.jsonl"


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


def read_source(path: Path, title_override: str | None) -> tuple[str, str, str]:
    """Return (title, html, raw_text)."""
    suffix = path.suffix.lower()
    if suffix == ".qmd":
        fail(
            "Quarto source: run `quarto render FILE --to html` and pass the HTML, or use the .md"
        )
    if suffix not in (".md", ".markdown", ".html", ".htm"):
        fail("source must be Markdown (.md) or HTML (.html)")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        fail(f"cannot read source: {exc}")

    if suffix in (".html", ".htm"):
        if not title_override:
            fail("HTML sources need --title")
        body = text.strip()
        if not body:
            fail("source is empty")
        return title_override, body + "\n", text

    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        fail("source is empty")
    heading = HEADING_RE.fullmatch(lines[first].strip())
    if heading:
        title = title_override or heading.group(1).strip()
        body_md = "\n".join(lines[:first] + lines[first + 1 :]).strip()
    elif title_override:
        title, body_md = title_override, text.strip()
    else:
        fail("no ATX heading on the first line; pass --title")
    if not body_md:
        fail("page body is empty")
    return title, render(body_md + "\n"), text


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


def digest(title: str, html: str) -> str:
    return hashlib.sha256(f"{title}\n{html}".encode()).hexdigest()[:16]


def as_text(fragment: str) -> list[str]:
    """Rough HTML → text lines for a human-readable diff."""
    fragment = re.sub(r"<link[^>]*>", "", fragment)
    fragment = re.sub(r"</(p|li|h\d|tr|div)>|<br\s*/?>", "\n", fragment, flags=re.I)
    text = htmllib.unescape(TAG_RE.sub("", fragment))
    return [line.strip() for line in text.splitlines() if line.strip()]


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


def write_page(args: list[str], html: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="dauber-page-") as tmpdir:
        body = Path(tmpdir) / "body.html"
        body.write_text(html, encoding="utf-8")
        data = dauber_json([*args, "--body-file", str(body)])
    return data if isinstance(data, dict) else {}


# --------------------------------------------------------------------------- log


def read_log(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def append_log(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("--title", help="page title (required for HTML sources)")
    ap.add_argument("--course", help="course ID or code (default: config)")
    ap.add_argument(
        "--publish", action="store_true", help="publish (students can see it)"
    )
    ap.add_argument("--module", help="module ID to place the page in (once)")
    ap.add_argument("--adopt", metavar="SLUG", help="manage an existing Canvas page")
    ap.add_argument("--html-out", type=Path, help="also write the generated HTML here")
    ap.add_argument("--apply", action="store_true", help="write to Canvas")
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

    title, html, raw = read_source(source, args.title)
    if args.html_out:
        args.html_out.write_text(html, encoding="utf-8")
    sha = digest(title, html)
    log_path = source.parent / LOG_NAME
    logged = [
        r for r in read_log(log_path) if r.get("source") == source.name and str(r.get("course")) == course
    ]  # fmt: skip

    warnings: list[str] = []
    for img in LOCAL_IMAGE_RE.findall(raw):
        warnings.append(f"local image will not upload: {img}")

    # Resolve target page.
    slug: str | None = None
    current: dict | None = None
    if args.adopt:
        slug = args.adopt
    elif logged:
        slug = str(logged[-1].get("slug"))
    if slug:
        current = dauber_json(
            ["pages", "show", "--course", course, slug], allow_fail=True
        )  # type: ignore[assignment]
        if not isinstance(current, dict) or not current.get("url"):
            if args.adopt:
                fail(f"--adopt: page {slug!r} not found in course {course}")
            warnings.append(
                f"logged page {slug!r} no longer exists; it will be re-created"
            )
            slug, current = None, None
        else:
            slug = str(current["url"])  # follows renames
    else:
        listed = dauber_json(["pages", "list", "--course", course, "--search", title])
        same = [
            p for p in (listed if isinstance(listed, list) else [])
            if str(p.get("title", "")).casefold().strip() == title.casefold().strip()
        ]  # fmt: skip
        if same:
            slugs = ", ".join(str(p.get("url")) for p in same)
            msg = f"Canvas already has a page titled {title!r} ({slugs}) not created from this file"
            if args.apply:
                fail(
                    f"{msg}; re-run with --adopt SLUG to manage it, or change the title"
                )
            warnings.append(
                f"{msg}; pass --adopt SLUG to update it instead of creating a duplicate"
            )

    # Decide action.
    if current is None:
        action = "CREATE"
        diff: list[str] = []
    else:
        remote_html = str(current.get("body_html") or "")
        same_body = html.strip() in remote_html
        same_title = str(current.get("title", "")) == title
        publish_change = args.publish and not current.get("published")
        action = (
            "NONE"
            if same_body and same_title and not publish_change
            else f"UPDATE {slug}"
        )
        diff = list(
            difflib.unified_diff(
                as_text(remote_html), as_text(html), "canvas", "local", lineterm="", n=1
            )
        )

    state = "published (students can see it)" if args.publish else "unpublished (draft)"
    if current is not None and not args.publish and current.get("published"):
        state = "published (unchanged; already visible to students)"

    print("=== Canvas page preview ===")
    print(f"Source:   {source}")
    print(f"Course:   {course} ({cfg.get('course_code', '?')})")
    print(f"Action:   {action}")
    print(f"Title:    {title}")
    print(f"State:    {state}")
    if args.module:
        print(f"Module:   {args.module} (added once, unpublished item)")
    if diff:
        print("--- text diff (canvas → local) ---")
        for line in diff[2:]:
            print(line)
    else:
        print("--- HTML body ---")
        print(html, end="")
    print("=== End preview ===")
    for w in warnings:
        print(f"WARNING: {w}")

    if not args.apply:
        return

    result: dict = dict(current or {})
    if action == "CREATE":
        cmd = ["pages", "create", "--course", course, title]
        if args.publish:
            cmd.append("--publish")
        result = write_page(cmd, html)
    elif action.startswith("UPDATE"):
        cmd = ["pages", "update", "--course", course, str(slug), "--title", title]
        if args.publish:
            cmd.append("--publish")
        result = write_page(cmd, html)
    else:
        print("No changes to the page.")

    final_slug = str(result.get("url") or slug or "")
    if args.module and final_slug:
        items = dauber_json(
            ["modules", "items", "list", "--course", course, args.module]
        )
        present = any(
            i.get("type") == "Page" and i.get("page_url") == final_slug
            for i in (items if isinstance(items, list) else [])
        )
        if present:
            print(f"Page already in module {args.module}.")
        else:
            dauber_json([
                "modules", "items", "create", "--course", course, args.module, title,
                "--type", "Page", "--page-url", final_slug,
            ])  # fmt: skip
            print(f"Added to module {args.module} (unpublished item).")

    adopted = bool(args.adopt) and not logged
    if action != "NONE" or args.module or adopted:
        append_log(log_path, {
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": source.name,
            "course": course,
            "action": "adopt" if adopted and action == "NONE" else action.split()[0].lower(),
            "page_id": result.get("page_id"),
            "slug": final_slug,
            "title": title,
            "sha": sha,
            "published": result.get("published"),
            "module": args.module,
            "html_url": result.get("html_url"),
        })  # fmt: skip
        print(f"Logged to {log_path}")
    if result.get("html_url"):
        print(f"URL: {result['html_url']}")


if __name__ == "__main__":
    main()
