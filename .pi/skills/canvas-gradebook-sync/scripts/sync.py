#!/usr/bin/env python3
"""Reconcile Canvas grades with an external gradebook CSV (dry run by default).

Join key: student email (CSV column ↔ Canvas enrollment email). A TOML map
file says which CSV columns feed which Canvas assignments and how to score.

  email_column = "student email"   # CSV header holding emails
  skip_rows = 1                    # data rows to skip after the header
  rule = "complete"                # complete: >0 → 1, 0 → 0 | points: raw score
  blank = "skip"                   # skip (leave Canvas alone) | zero
  include_test_student = false

  [columns]                        # CSV header = Canvas assignment ID
  "A. Análisis. (Capítulo 1 - p. 13)" = 706001

  # or, instead of [columns]:
  match_by_name = true             # CSV header == Canvas assignment name
  column_pattern = "Cap[íi]tulo"   # regex; only matching CSV headers

Dry run prints counts, a per-assignment table, and a plan id. Apply needs the
user-approved plan id: --apply --confirm APPLY --plan-id ID. Apply re-reads
Canvas and refuses if anything changed since the dry run. Grades that would
go down are held unless --allow-decrease. Output and logs carry Canvas user
IDs only, never emails or names.

Usage:
  sync.py --csv FILE --map FILE [--course ID] [--allow-decrease]
  sync.py --csv FILE --map FILE --apply --confirm APPLY --plan-id ID
"""

from __future__ import annotations

import argparse
import csv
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
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

MAP_KEYS = {
    "email_column", "skip_rows", "rule", "blank", "include_test_student",
    "columns", "match_by_name", "column_pattern",
}  # fmt: skip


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


def load_map(path: Path) -> dict:
    try:
        spec = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        fail(f"cannot read map {path}: {exc}")
    unknown = set(spec) - MAP_KEYS
    if unknown:
        fail(f"unknown map key(s): {', '.join(sorted(unknown))}")
    spec.setdefault("email_column", "student email")
    spec.setdefault("skip_rows", 0)
    spec.setdefault("rule", "complete")
    spec.setdefault("blank", "skip")
    if spec["rule"] not in ("complete", "points"):
        fail('rule must be "complete" or "points"')
    if spec["blank"] not in ("skip", "zero"):
        fail('blank must be "skip" or "zero"')
    if bool(spec.get("columns")) == bool(spec.get("match_by_name")):
        fail("map needs exactly one of [columns] or match_by_name = true")
    return spec


# --------------------------------------------------------------------------- dauber


def _dauber() -> str:
    path = shutil.which("dauber")
    if path is None:
        fail("dauber not found on PATH")
    return path


def dauber_json(args: list[str]) -> object:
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


def submit_grade(course: str, aid: int, uid: int, grade: float) -> tuple[bool, str]:
    result = subprocess.run(
        [_dauber(), "--format", "json", "grading", "submit", "--course", course,
         str(aid), str(uid), f"{grade:g}"],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if result.returncode == 0:
        return True, ""
    return False, (result.stderr.strip().splitlines() or ["unknown error"])[-1][:300]


def find_root(start: Path) -> Path:
    """Project root: nearest ancestor with dauber/config.toml, else *start*."""
    for d in [start, *start.parents]:
        if (d / "dauber" / "config.toml").is_file():
            return d
    return start


# --------------------------------------------------------------------------- csv


def read_csv(path: Path, spec: dict) -> tuple[list[str], list[dict[str, str]]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh))
    except (OSError, UnicodeDecodeError) as exc:
        fail(f"cannot read CSV {path}: {exc}")
    if not rows:
        fail("CSV is empty")
    headers = [h.strip() for h in rows[0]]
    if spec["email_column"] not in headers:
        fail(f"CSV has no column {spec['email_column']!r}")
    data = []
    for row in rows[1 + int(spec["skip_rows"]) :]:
        if not any(cell.strip() for cell in row):
            continue
        data.append(
            {h: (row[i].strip() if i < len(row) else "") for i, h in enumerate(headers)}
        )
    return headers, data


# --------------------------------------------------------------------------- plan


@dataclass(frozen=True)
class Cell:
    assignment_id: int
    user_id: int
    before: float | None
    after: float

    @property
    def decrease(self) -> bool:
        return self.before is not None and self.after < self.before


def target_score(
    raw: str, rule: str, blank: str, maximum: float, column: str
) -> float | None:
    if raw == "":
        return 0.0 if blank == "zero" else None
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return 0.0 if blank == "zero" else None
    if rule == "complete":
        return 1.0 if value > 0 else 0.0
    if value < 0:
        fail(f"negative score {value:g} in column {column!r}")
    if maximum and value > maximum:
        fail(
            f"score {value:g} in column {column!r} exceeds points_possible {maximum:g}"
        )
    return value


def build_plan(args: argparse.Namespace, course: str) -> dict:
    spec = load_map(args.map)
    headers, rows = read_csv(args.csv, spec)

    enrollments = dauber_json(["courses", "enrollments", "--course", course])
    assignments = dauber_json(["assignments", "list", "--course", course])
    if not isinstance(enrollments, list) or not isinstance(assignments, list):
        fail("unexpected dauber output")
    by_id = {int(a["id"]): a for a in assignments}
    by_name = {str(a.get("name", "")).strip(): int(a["id"]) for a in assignments}

    # Column → assignment mapping.
    mapping: dict[str, int] = {}
    if spec.get("columns"):
        for col, aid in spec["columns"].items():
            if col not in headers:
                fail(f"map column {col!r} not found in CSV headers")
            if int(aid) not in by_id:
                fail(
                    f"map column {col!r} → assignment {aid} not found in course {course}"
                )
            mapping[col] = int(aid)
    else:
        pattern = re.compile(spec.get("column_pattern") or ".")
        for col in headers:
            if col != spec["email_column"] and pattern.search(col) and col in by_name:
                mapping[col] = by_name[col]
        if not mapping:
            fail("match_by_name found no CSV header equal to a Canvas assignment name")
    unmapped = [h for h in headers if h not in mapping and h != spec["email_column"]]
    # Canvas rejects grades on unpublished assignments with a bare
    # "unauthorized" (verified live 2026-12-03); surface it up front.
    unpublished = sorted(
        aid for aid in set(mapping.values()) if by_id[aid].get("published") is False
    )

    # Students: email → user id (test student excluded unless asked).
    include_test = bool(spec.get("include_test_student"))
    email_to_uid: dict[str, int] = {}
    for e in enrollments:
        if not e.get("is_student", e.get("role") == "StudentEnrollment"):
            continue
        if e.get("is_test_student") and not include_test:
            continue
        email = str(e.get("email") or "").strip().lower()
        if email:
            email_to_uid.setdefault(email, int(e["id"]))

    current: dict[int, dict[int, float | None]] = {}
    for aid in sorted(set(mapping.values())):
        subs = dauber_json(["grading", "submissions", "--course", course, str(aid)])
        current[aid] = {
            int(s["user_id"]): (
                float(s["score"]) if s.get("score") is not None else None
            )
            for s in (subs if isinstance(subs, list) else [])
        }

    stats: Counter[str] = Counter()
    changes: list[Cell] = []
    held: list[Cell] = []
    for row in rows:
        email = row.get(spec["email_column"], "").strip().lower()
        if not email:
            continue
        uid = email_to_uid.get(email)
        if uid is None:
            stats["not_enrolled"] += 1
            continue
        for col, aid in mapping.items():
            maximum = float(by_id[aid].get("points_possible") or 0)
            after = target_score(
                row.get(col, ""), spec["rule"], spec["blank"], maximum, col
            )
            if after is None:
                stats["blank"] += 1
                continue
            before = current[aid].get(uid)
            if before is not None and abs(before - after) < 1e-9:
                stats["unchanged"] += 1
                continue
            cell = Cell(aid, uid, before, after)
            if cell.decrease and not args.allow_decrease:
                held.append(cell)
            else:
                changes.append(cell)

    # Plan id binds the approved plan to inputs + current Canvas state.
    fingerprint = json.dumps(
        {
            "course": course,
            "csv": hashlib.sha256(args.csv.read_bytes()).hexdigest(),
            "map": hashlib.sha256(args.map.read_bytes()).hexdigest(),
            "allow_decrease": bool(args.allow_decrease),
            "unpublished": unpublished,
            "changes": sorted(
                (c.assignment_id, c.user_id, c.before, c.after) for c in changes
            ),
        },
        sort_keys=True,
    )
    return {
        "plan_id": hashlib.sha256(fingerprint.encode()).hexdigest()[:12],
        "spec": spec,
        "mapping": mapping,
        "names": {aid: str(by_id[aid].get("name", "")) for aid in mapping.values()},
        "unmapped": unmapped,
        "unpublished": unpublished,
        "changes": changes,
        "held": held,
        "stats": stats,
    }


def print_plan(plan: dict, course: str) -> None:
    changes: list[Cell] = plan["changes"]
    stats: Counter[str] = plan["stats"]
    per: dict[int, Counter[str]] = defaultdict(Counter)
    for c in changes:
        kind = "new" if c.before is None else ("up" if c.after > c.before else "down")
        per[c.assignment_id][kind] += 1
    for c in plan["held"]:
        per[c.assignment_id]["held"] += 1

    print(f"Course:   {course}")
    print(f"Rule:     {plan['spec']['rule']}  Blank: {plan['spec']['blank']}")
    print(f"Mapped columns: {len(plan['mapping'])}")
    print(f"{'assignment':>10}  {'new':>4} {'up':>4} {'down':>4} {'held':>4}  name")
    for aid in sorted(set(plan["mapping"].values())):
        k = per.get(aid, Counter())
        print(
            f"{aid:>10}  {k['new']:>4} {k['up']:>4} {k['down']:>4} {k['held']:>4}  {plan['names'][aid]}"
        )
    print(f"Changes: {len(changes)}")
    print(f"Unchanged: {stats['unchanged']}")
    print(f"Blank (skipped): {stats['blank']}")
    print(f"Held (would lower a grade): {len(plan['held'])}")
    print(f"CSV rows not enrolled: {stats['not_enrolled']}")
    if plan["held"]:
        print(
            "  Held cells keep their current Canvas grade. Re-run with --allow-decrease"
        )
        print("  only if the user confirms the lower grades are correct.")
    if plan["unpublished"]:
        ids = ", ".join(str(a) for a in plan["unpublished"])
        print(f"BLOCKER: unpublished assignment(s) {ids}; Canvas refuses grades on")
        print("  unpublished assignments. Publish them (with the user's OK) first.")
    if plan["unmapped"]:
        print(
            f"Unmapped CSV columns ({len(plan['unmapped'])}): {', '.join(plan['unmapped'])}"
        )
    if changes:
        print("Sample (assignment, uid: before → after):")
        for c in changes[:10]:
            before = "—" if c.before is None else f"{c.before:g}"
            print(f"  {c.assignment_id}, uid {c.user_id}: {before} → {c.after:g}")
    print(f"Plan id: {plan['plan_id']}")


# --------------------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", required=True, type=Path)
    ap.add_argument("--map", required=True, type=Path)
    ap.add_argument("--course", help="course ID or code (default: config)")
    ap.add_argument("--allow-decrease", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm", help="must be exactly APPLY")
    ap.add_argument("--plan-id", help="plan id from the approved dry run")
    args = ap.parse_args()

    if args.apply and args.confirm != "APPLY":
        fail(
            "writing grades requires --apply --confirm APPLY (only after user approval)"
        )
    if args.apply and not args.plan_id:
        fail("--apply needs --plan-id from the dry run the user approved")

    args.csv = args.csv.resolve()
    args.map = args.map.resolve()
    cfg = load_config(args.csv.parent)
    course = args.course or (
        str(cfg["canvas_course_id"]) if "canvas_course_id" in cfg else None
    )
    if not course:
        fail("no course: pass --course or set canvas_course_id in dauber/config.toml")

    plan = build_plan(args, course)
    print(
        "=== DRY RUN: canvas-gradebook-sync ==="
        if not args.apply
        else "=== APPLY: canvas-gradebook-sync ==="
    )
    print_plan(plan, course)

    if not args.apply:
        print("Nothing written. After the user approves, re-run with:")
        print(f"  --apply --confirm APPLY --plan-id {plan['plan_id']}")
        return

    if plan["plan_id"] != args.plan_id:
        fail(
            "the plan changed since the dry run (CSV, map, or Canvas grades "
            "changed since it was reviewed); re-run the dry run and get approval again"
        )
    if not plan["changes"]:
        print("No grade changes to apply.")
        return
    blocked = sorted(
        {c.assignment_id for c in plan["changes"]} & set(plan["unpublished"])
    )
    if blocked:
        fail(
            f"assignment(s) {', '.join(map(str, blocked))} are unpublished; Canvas refuses "
            "grades on unpublished assignments. Publish them first, then re-run the dry run"
        )

    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    # Grades + user IDs are student records: keep them in a gitignored subfolder.
    log_dir = find_root(args.csv.parent) / "dauber" / "logs" / "gradebook"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"sync-{stamp}.jsonl"
    ok = failed = 0
    with log_path.open("w", encoding="utf-8") as log:
        for c in plan["changes"]:
            success, error = submit_grade(course, c.assignment_id, c.user_id, c.after)
            ok += success
            failed += not success
            log.write(json.dumps({
                "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "plan_id": plan["plan_id"],
                "course": course,
                "assignment_id": c.assignment_id,
                "user_id": c.user_id,
                "before": c.before,
                "after": c.after,
                "ok": success,
                **({"error": error} if error else {}),
            }) + "\n")  # fmt: skip
    print(f"Applied: {ok} ok, {failed} failed. Log: {log_path}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
