"""Tests for .agents/skills/canvas-assignments/scripts/assignment.py (stubbed)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

SKILL = "canvas-assignments"
SCRIPT = "assignment.py"
LEGACY_LOG = ".canvas-assignments.jsonl"
LOG = "dauber/logs/assignments.jsonl"

SPEC = """+++
points = 20
group = "Tareas"
due = "2099-02-10T23:59:00-05:00"
unlock = "2099-02-01T08:00:00-05:00"
types = ["online_text_entry", "online_upload"]
rubric = 555
+++

# Mesa redonda 2 (alternativa)

Lee las dos fuentes y escribe un "análisis" con $HOME.

Segundo párrafo.
"""

GROUPS = [
    {"id": 12246, "name": "Tareas", "group_weight": 0.0, "position": 1},
    {"id": 16942, "name": "Discusiones", "group_weight": 0.0, "position": 2},
]
ASSIGNMENTS = [
    {"id": 1, "name": "Otro", "assignment_group_id": 12246},
    {"id": 2, "name": "Foro", "assignment_group_id": 16942},
]


def _canvas(stub_env, assignments=ASSIGNMENTS) -> None:
    stub_env.respond("assignments groups", GROUPS)
    stub_env.respond("assignments list", assignments)
    stub_env.respond("rubrics show", {"id": 555, "title": "R", "points_possible": 20.0})


@pytest.fixture()
def course(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "dauber").mkdir(parents=True)
    (root / "dauber" / "config.toml").write_text(
        "canvas_course_id = 23788\n", encoding="utf-8"
    )
    (root / "tareas").mkdir()
    return root


def _src(course: Path, text: str = SPEC, name: str = "mesa-02.md") -> Path:
    p = course / "tareas" / name
    p.write_text(text, encoding="utf-8")
    return p


def _created(**extra: object) -> dict:
    return {
        "id": 900,
        "name": "Mesa redonda 2 (alternativa)",
        "assignment_group_id": 12246,
        "points_possible": 20.0,
        "due_at": "2099-02-11T04:59:00Z",
        "published": False,
        "html_url": "https://canvas.test/courses/23788/assignments/900",
        **extra,
    }


def _writes(stub_env) -> list[dict]:
    return [
        c
        for c in stub_env.calls()
        if any(w in c["argv"] for w in ("create", "update", "attach"))
    ]


def _log(course: Path) -> list[dict]:
    return [json.loads(x) for x in (course / LOG).read_text("utf-8").splitlines()]


def test_preview_create_no_writes(stub_env, run_skill_script, course):
    _canvas(stub_env)
    r = run_skill_script(SKILL, SCRIPT, str(_src(course)), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "Action:   CREATE" in r.stdout
    assert "Group:    Tareas (12246)" in r.stdout
    assert "Points:   20" in r.stdout
    assert "Due:      2099-02-10" in r.stdout
    assert "Rubric:   555" in r.stdout
    assert "unpublished" in r.stdout
    assert "<p>Segundo párrafo.</p>" in r.stdout
    assert _writes(stub_env) == []


def test_apply_requires_confirm_before_any_call(stub_env, run_skill_script, course):
    r = run_skill_script(SKILL, SCRIPT, str(_src(course)), "--apply", cwd=course)
    assert r.returncode == 2
    assert "--confirm APPLY" in r.stderr
    assert stub_env.calls() == []


def test_create_then_attach_rubric_and_log(stub_env, run_skill_script, course):
    _canvas(stub_env)
    stub_env.respond("assignments create", _created())
    stub_env.respond("rubrics attach", {"rubric_id": 555, "assignment_id": 900})
    r = run_skill_script(
        SKILL, SCRIPT, str(_src(course)), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    create, attach = _writes(stub_env)
    argv = create["argv"]
    assert argv[2:4] == ["assignments", "create"]
    assert argv[argv.index("--group") + 1] == "12246"
    assert argv[argv.index("--points") + 1] == "20"
    assert argv[argv.index("--due") + 1] == "2099-02-10T23:59:00-05:00"
    assert argv[argv.index("--unlock-at") + 1] == "2099-02-01T08:00:00-05:00"
    assert argv[argv.index("--types") + 1] == "online_text_entry,online_upload"
    assert "--publish" not in argv
    assert '"análisis" con $HOME' in create["description_file_content"]
    assert attach["argv"][2:6] == ["rubrics", "attach", "--course", "23788"]
    assert attach["argv"][6:8] == ["555", "900"]
    assert "--use-for-grading" in attach["argv"]
    [rec] = _log(course)
    assert rec["assignment_id"] == 900
    assert rec["action"] == "create"
    assert rec["rubric"] == 555


def test_logged_assignment_updates_in_place(stub_env, run_skill_script, course):
    src = _src(course)
    (course / "tareas" / LEGACY_LOG).write_text(
        json.dumps({"source": "mesa-02.md", "course": "23788", "assignment_id": 900})
        + "\n",
        encoding="utf-8",
    )
    _canvas(stub_env)
    stub_env.respond(
        "assignments show",
        {**_created(), "description_html": "<link x><p>viejo</p>",
         "points_possible": 10.0, "rubric": None},
    )  # fmt: skip
    stub_env.respond("assignments update", _created())
    stub_env.respond("rubrics attach", {})
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "Action:   UPDATE 900" in r.stdout
    assert "points: 10.0 → 20" in r.stdout
    assert "\n-viejo\n" in r.stdout
    update = [w for w in _writes(stub_env) if "update" in w["argv"]][0]["argv"]
    assert update[2:4] == ["assignments", "update"]
    assert "900" in update


def test_unchanged_assignment_is_noop(stub_env, run_skill_script, course):
    src = _src(course)
    _canvas(stub_env)
    stub_env.respond("assignments create", _created())
    stub_env.respond("rubrics attach", {})
    run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    html = _writes(stub_env)[0]["description_file_content"]
    stub_env.respond(
        "assignments show",
        {**_created(), "description_html": "<link x>" + html,
         "unlock_at": "2099-02-01T13:00:00Z", "lock_at": None,
         "submission_types": "online_text_entry, online_upload",
         "rubric": [{"id": "c1"}], "rubric_settings": {"id": 555}},
    )  # fmt: skip
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "Action:   NONE" in r.stdout
    assert len(_writes(stub_env)) == 2  # only the first run's create + attach


def test_unknown_group_name_fails_before_writes(stub_env, run_skill_script, course):
    _canvas(stub_env)
    src = _src(course, SPEC.replace('group = "Tareas"', 'group = "Exámenes"'))
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 2
    assert "Exámenes" in r.stderr
    assert "Tareas" in r.stderr  # lists known groups
    assert _writes(stub_env) == []


def test_same_name_unlogged_requires_adopt(stub_env, run_skill_script, course):
    _canvas(
        stub_env,
        [*ASSIGNMENTS, {"id": 77, "name": "Mesa redonda 2 (alternativa)",
                        "assignment_group_id": 12246}],
    )  # fmt: skip
    r = run_skill_script(
        SKILL, SCRIPT, str(_src(course)), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 2
    assert "--adopt 77" in r.stderr
    assert _writes(stub_env) == []


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ('due = "next friday"', "ISO 8601"),
        ('due = "2099-02-10T23:59:00"', "offset"),
        ("points_line", "points"),
        ('colour = "red"', "colour"),
    ],
)
def test_spec_validation(stub_env, run_skill_script, course, line, message):
    if line == "points_line":
        text = SPEC.replace("points = 20", "points = -5")
    else:
        text = SPEC.replace('due = "2099-02-10T23:59:00-05:00"', line)
    r = run_skill_script(SKILL, SCRIPT, str(_src(course, text)), cwd=course)
    assert r.returncode == 2
    assert message in r.stderr
    assert stub_env.calls() == []


def test_due_before_unlock_rejected(stub_env, run_skill_script, course):
    text = SPEC.replace("2099-02-01T08:00:00", "2099-03-01T08:00:00")
    r = run_skill_script(SKILL, SCRIPT, str(_src(course, text)), cwd=course)
    assert r.returncode == 2
    assert "unlock <= due <= lock" in r.stderr


def test_no_front_matter_needs_flags(stub_env, run_skill_script, course):
    _canvas(stub_env)
    src = _src(course, "# Tarea simple\n\nTexto.\n", "simple.md")
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "Points:   (not set)" in r.stdout
    assert "WARNING: no points set" in r.stdout


def test_rubric_points_mismatch_warns(stub_env, run_skill_script, course):
    """Attaching a grading rubric resets points to the rubric total in Canvas
    (verified live). Warn when spec points differ from the rubric's."""
    _canvas(stub_env)
    stub_env.respond("rubrics show", {"id": 555, "title": "R", "points_possible": 30.0})
    r = run_skill_script(SKILL, SCRIPT, str(_src(course)), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "rubric 555 totals 30" in r.stdout
    assert "points = 20" in r.stdout
