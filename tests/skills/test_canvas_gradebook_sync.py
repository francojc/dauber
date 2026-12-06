"""Tests for .agents/skills/canvas-gradebook-sync/scripts/sync.py (stubbed)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

SKILL = "canvas-gradebook-sync"
SCRIPT = "sync.py"

CSV = (
    "student id,student name,student email,Total Points,Act A,Act B,Ignored\n"
    ",,,,10,10,10\n"
    "1,Ana,ANA@x.edu,20,8,0,5\n"
    "2,Ben,ben@x.edu,10,,10,5\n"
    "3,Cy,cy@x.edu,0,0,0,0\n"
    "4,Dee,dee@not-enrolled.edu,10,10,0,0\n"
)

MAP = """
email_column = "student email"
skip_rows = 1
rule = "complete"

[columns]
"Act A" = 101
"Act B" = 102
"""

ENROLLMENTS = [
    {"id": 1, "email": "ana@x.edu", "roles": ["StudentEnrollment"],
     "is_student": True, "is_test_student": False},
    {"id": 2, "email": "ben@x.edu", "roles": ["StudentEnrollment"],
     "is_student": True, "is_test_student": False},
    {"id": 3, "email": "cy@x.edu", "roles": ["StudentEnrollment"],
     "is_student": True, "is_test_student": False},
    {"id": 9, "email": "teacher@x.edu", "roles": ["TeacherEnrollment"],
     "is_student": False, "is_test_student": False},
]  # fmt: skip
ASSIGNMENTS = [
    {"id": 101, "name": "Act A", "points_possible": 1.0},
    {"id": 102, "name": "Act B", "points_possible": 1.0},
    {"id": 103, "name": "Other", "points_possible": 5.0},
]


@pytest.fixture()
def work(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "dauber").mkdir(parents=True)
    (root / "dauber" / "config.toml").write_text("canvas_course_id = 77\n", "utf-8")
    d = root / "cuaderno"
    d.mkdir()
    (d / "export.csv").write_text(CSV, encoding="utf-8")
    (d / "map.toml").write_text(MAP, encoding="utf-8")
    return root


def _canvas(stub_env, a101=None, a102=None) -> None:
    stub_env.respond("courses enrollments", ENROLLMENTS)
    stub_env.respond("assignments list", ASSIGNMENTS)
    stub_env.respond(
        "grading submissions --course 77 101",
        a101 if a101 is not None else [{"user_id": 1, "score": None}],
    )
    stub_env.respond(
        "grading submissions --course 77 102",
        a102 if a102 is not None else [{"user_id": 2, "score": 1.0}],
    )
    stub_env.respond("grading submit", {"id": 1})


def _run(run_skill_script, work: Path, *extra: str):
    return run_skill_script(
        SKILL, SCRIPT, "--csv", "cuaderno/export.csv", "--map", "cuaderno/map.toml",
        *extra, cwd=work,
    )  # fmt: skip


def _plan_id(stdout: str) -> str:
    m = re.search(r"Plan id: (\w+)", stdout)
    assert m, stdout
    return m.group(1)


def _submits(stub_env) -> list[list[str]]:
    return [c["argv"] for c in stub_env.calls() if "submit" in c["argv"]]


def test_dry_run_plan(stub_env, run_skill_script, work):
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    # Ana: A=8 → 1 (new), B=0 → 0 (new). Ben: A blank → skip; B=10 → 1 (same).
    # Cy: A=0 → 0, B=0 → 0 (new).
    assert "Changes: 4" in out
    assert "Unchanged: 1" in out
    assert "Blank (skipped): 1" in out
    assert "not enrolled: 1" in out
    assert "dee@not-enrolled.edu" not in out  # no emails printed
    assert "Ignored" in out  # unmapped column reported
    assert "DRY RUN" in out
    assert _submits(stub_env) == []


def test_apply_requires_confirm_before_any_call(stub_env, run_skill_script, work):
    r = _run(run_skill_script, work, "--apply", "--plan-id", "x")
    assert r.returncode == 2
    assert "--confirm APPLY" in r.stderr
    assert stub_env.calls() == []


def test_apply_requires_plan_id(stub_env, run_skill_script, work):
    r = _run(run_skill_script, work, "--apply", "--confirm", "APPLY")
    assert r.returncode == 2
    assert "--plan-id" in r.stderr
    assert stub_env.calls() == []


def test_apply_writes_reviewed_plan_and_logs(stub_env, run_skill_script, work):
    _canvas(stub_env)
    plan_id = _plan_id(_run(run_skill_script, work).stdout)
    r = _run(
        run_skill_script, work, "--apply", "--confirm", "APPLY", "--plan-id", plan_id
    )
    assert r.returncode == 0, r.stderr
    writes = sorted((a[-3], a[-2], a[-1]) for a in _submits(stub_env))
    assert writes == [
        ("101", "1", "1"),
        ("101", "3", "0"),
        ("102", "1", "0"),
        ("102", "3", "0"),
    ]
    for argv in _submits(stub_env):
        assert argv[argv.index("--course") + 1] == "77"
    logs = list((work / "dauber" / "logs" / "gradebook").glob("sync-*.jsonl"))
    assert len(logs) == 1
    records = [json.loads(x) for x in logs[0].read_text("utf-8").splitlines()]
    assert len(records) == 4
    assert all("email" not in rec for rec in records)
    assert all(rec["ok"] for rec in records)
    assert {rec["plan_id"] for rec in records} == {plan_id}


def test_apply_refuses_when_canvas_drifted(stub_env, run_skill_script, work):
    _canvas(stub_env)
    plan_id = _plan_id(_run(run_skill_script, work).stdout)
    # Someone graded Ana on Act A in Canvas after the dry run.
    _canvas(stub_env, a101=[{"user_id": 1, "score": 1.0}])
    r = _run(
        run_skill_script, work, "--apply", "--confirm", "APPLY", "--plan-id", plan_id
    )
    assert r.returncode == 2
    assert "changed since" in r.stderr
    assert _submits(stub_env) == []


def test_decrease_held_without_flag(stub_env, run_skill_script, work):
    _canvas(stub_env, a102=[{"user_id": 1, "score": 1.0}, {"user_id": 2, "score": 1.0}])
    r = _run(run_skill_script, work)
    assert r.returncode == 0, r.stderr
    assert "Held (would lower a grade): 1" in r.stdout
    assert "--allow-decrease" in r.stdout
    r2 = _run(run_skill_script, work, "--allow-decrease")
    assert "Held (would lower a grade): 0" in r2.stdout
    assert _plan_id(r.stdout) != _plan_id(r2.stdout)


def test_blank_zero_policy(stub_env, run_skill_script, work):
    (work / "cuaderno" / "map.toml").write_text(
        MAP.replace("[columns]", 'blank = "zero"\n\n[columns]'), "utf-8"
    )
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert "Blank (skipped): 0" in r.stdout
    assert "Changes: 5" in r.stdout


def test_points_rule_rejects_over_max(stub_env, run_skill_script, work):
    (work / "cuaderno" / "map.toml").write_text(
        MAP.replace('rule = "complete"', 'rule = "points"'), "utf-8"
    )
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert r.returncode == 2
    assert "exceeds" in r.stderr  # Ana's 8 > points_possible 1


def test_map_validation(stub_env, run_skill_script, work):
    (work / "cuaderno" / "map.toml").write_text(
        MAP.replace('"Act B" = 102', '"Act B" = 999'), "utf-8"
    )
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert r.returncode == 2
    assert "999" in r.stderr


def test_unknown_csv_column_in_map(stub_env, run_skill_script, work):
    (work / "cuaderno" / "map.toml").write_text(MAP + '"Act Z" = 103\n', "utf-8")
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert r.returncode == 2
    assert "Act Z" in r.stderr


def test_test_student_excluded_by_default(stub_env, run_skill_script, work):
    enrollments = [
        *ENROLLMENTS,
        {"id": 50, "email": "ana@x.edu", "roles": ["StudentViewEnrollment"],
         "is_student": True, "is_test_student": True},
    ]  # fmt: skip
    _canvas(stub_env)
    stub_env.respond("courses enrollments", enrollments)
    r = _run(run_skill_script, work)
    assert r.returncode == 0, r.stderr
    assert "uid 50" not in r.stdout


def test_match_by_name(stub_env, run_skill_script, work):
    (work / "cuaderno" / "map.toml").write_text(
        'email_column = "student email"\nskip_rows = 1\nrule = "complete"\n'
        'match_by_name = true\ncolumn_pattern = "^Act "\n',
        "utf-8",
    )
    _canvas(stub_env)
    r = _run(run_skill_script, work)
    assert r.returncode == 0, r.stderr
    assert "Changes: 4" in r.stdout


def test_unpublished_assignment_blocks_apply(stub_env, run_skill_script, work):
    """Canvas answers 'unauthorized' when grading an unpublished assignment
    (verified live 2026-12-03). Catch it in the dry run instead."""
    _canvas(stub_env)
    stub_env.respond(
        "assignments list",
        [{**ASSIGNMENTS[0], "published": False}, *ASSIGNMENTS[1:]],
    )
    r = _run(run_skill_script, work)
    assert r.returncode == 0, r.stderr
    assert "unpublished" in r.stdout
    assert "101" in r.stdout
    plan_id = _plan_id(r.stdout)
    r2 = _run(
        run_skill_script, work, "--apply", "--confirm", "APPLY", "--plan-id", plan_id
    )
    assert r2.returncode == 2
    assert "unpublished" in r2.stderr
    assert _submits(stub_env) == []


def test_plan_id_changes_when_publish_state_changes(stub_env, run_skill_script, work):
    """A plan reviewed while blocked must not be reusable after publishing."""
    _canvas(stub_env)
    stub_env.respond(
        "assignments list",
        [{**ASSIGNMENTS[0], "published": False}, *ASSIGNMENTS[1:]],
    )
    blocked_id = _plan_id(_run(run_skill_script, work).stdout)
    stub_env.respond(
        "assignments list",
        [{**ASSIGNMENTS[0], "published": True}, *ASSIGNMENTS[1:]],
    )
    r = _run(
        run_skill_script, work, "--apply", "--confirm", "APPLY", "--plan-id", blocked_id
    )
    assert r.returncode == 2
    assert "plan changed" in r.stderr
    assert _submits(stub_env) == []


def test_log_goes_to_gitignored_gradebook_folder_not_next_to_csv(
    stub_env, run_skill_script, work
):
    _canvas(stub_env)
    plan_id = _plan_id(_run(run_skill_script, work).stdout)
    r = _run(
        run_skill_script, work, "--apply", "--confirm", "APPLY", "--plan-id", plan_id
    )
    assert r.returncode == 0, r.stderr
    assert list((work / "dauber" / "logs" / "gradebook").glob("sync-*.jsonl"))
    assert not list((work / "cuaderno").glob("*.jsonl"))
