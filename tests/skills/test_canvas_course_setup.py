"""Tests for .agents/skills/canvas-course-setup/scripts/setup_course.py (stubbed)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

SKILL = "canvas-course-setup"
SCRIPT = "setup_course.py"

COURSES = [
    {"id": 23788, "course_code": "Sandbox 2", "name": "Jerid Francom Sandbox 2",
     "term": "Default Term", "total_students": 2},
    {"id": 90001, "course_code": "SPA-282-A", "name": "SPA 282 Spring",
     "term": "Spring 2027", "total_students": 18},
]  # fmt: skip
COURSE = {"id": 90001, "course_code": "SPA-282-A", "name": "SPA 282 Spring",
          "time_zone": "America/New_York"}  # fmt: skip
ENROLLMENTS = [
    {"id": 1, "role": "TeacherEnrollment",
     "roles": ["TeacherEnrollment", "StudentEnrollment"]},
    {"id": 2, "role": "StudentEnrollment", "roles": ["StudentEnrollment"]},
    {"id": 3, "role": "StudentEnrollment", "roles": ["StudentViewEnrollment"]},
]  # fmt: skip
ASSIGNMENTS = [{"id": 10, "published": True}, {"id": 11, "published": False}]
MODULES = [{"id": 20}]


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "spa282"
    root.mkdir()
    return root


def _canvas(stub_env) -> None:
    stub_env.respond("courses list", COURSES)
    stub_env.respond("courses show", COURSE)
    stub_env.respond("courses enrollments", ENROLLMENTS)
    stub_env.respond("assignments list", ASSIGNMENTS)
    stub_env.respond("modules list", MODULES)


def test_courses_lists_candidates_read_only(stub_env, run_skill_script, repo):
    _canvas(stub_env)
    r = run_skill_script(SKILL, SCRIPT, "courses", "--match", "spa", cwd=repo)
    assert r.returncode == 0, r.stderr
    assert "90001" in r.stdout
    assert "23788" not in r.stdout
    assert [c["argv"][2:4] for c in stub_env.calls()] == [["courses", "list"]]


def test_plan_is_dry_run(stub_env, run_skill_script, repo):
    _canvas(stub_env)
    r = run_skill_script(
        SKILL, SCRIPT, "plan", "--course", "90001",
        "--set", "feedback_language=Spanish", cwd=repo,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    assert "DRY RUN" in r.stdout
    assert "canvas_course_id = 90001" in r.stdout
    assert 'course_code = "SPA-282-A"' in r.stdout
    assert 'term = "Spring"' in r.stdout
    assert "year = 2027" in r.stdout
    assert "Students: 2" in r.stdout
    assert "Test student: 1" in r.stdout
    assert "Assignments: 2 (1 published)" in r.stdout
    assert not (repo / "dauber" / "config.toml").exists()
    assert not (repo / ".gitignore").exists()
    assert not any("init" in c["argv"] for c in stub_env.calls())


def test_apply_requires_confirm_before_any_call(stub_env, run_skill_script, repo):
    r = run_skill_script(SKILL, SCRIPT, "apply", "--course", "90001", cwd=repo)
    assert r.returncode == 2
    assert "--confirm WRITE" in r.stderr
    assert stub_env.calls() == []


def test_apply_writes_config_via_dauber_and_gitignore(stub_env, run_skill_script, repo):
    _canvas(stub_env)
    stub_env.respond("config init", {})
    r = run_skill_script(
        SKILL, SCRIPT, "apply", "--course", "90001",
        "--set", "feedback_language=Spanish", "--set", "anonymize=true",
        "--confirm", "WRITE", cwd=repo,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    init = [c for c in stub_env.calls() if "init" in c["argv"]][0]["argv"]
    assert init[:3] == ["config", "init", "--base"]
    assert "--no-input" in init
    sets = {init[i + 1] for i, a in enumerate(init) if a == "--set"}
    assert {"canvas_course_id=90001", "course_code=SPA-282-A", "term=Spring",
            "year=2027", "feedback_language=Spanish", "anonymize=true",
            "course_title=SPA 282 Spring"} <= sets  # fmt: skip

    gi = (repo / ".gitignore").read_text(encoding="utf-8")
    assert "# dauber (canvas-course-setup)" in gi
    assert ".claude/assessments/" in gi
    assert "_evaluaciones/entregas/" in gi
    log = json.loads(
        (repo / "dauber" / "logs" / "setup.jsonl").read_text().splitlines()[-1]
    )
    assert log["course"] == 90001
    assert "gitignore" in log["changed"]


def test_apply_gitignore_idempotent(stub_env, run_skill_script, repo):
    _canvas(stub_env)
    stub_env.respond("config init", {})
    (repo / ".gitignore").write_text("_site/\n.claude/assessments/\n", encoding="utf-8")
    args = ("apply", "--course", "90001", "--confirm", "WRITE")
    assert run_skill_script(SKILL, SCRIPT, *args, cwd=repo).returncode == 0
    first = (repo / ".gitignore").read_text(encoding="utf-8")
    assert first.count(".claude/assessments/") == 1
    assert first.startswith("_site/\n")
    assert run_skill_script(SKILL, SCRIPT, *args, cwd=repo).returncode == 0
    assert (repo / ".gitignore").read_text(encoding="utf-8") == first


def test_set_rejects_credentials(stub_env, run_skill_script, repo):
    r = run_skill_script(
        SKILL, SCRIPT, "plan", "--course", "90001",
        "--set", "canvas_api_key_command=pass show x", cwd=repo,
    )  # fmt: skip
    assert r.returncode == 2
    assert "global" in r.stderr
    assert stub_env.calls() == []


def test_course_not_found(stub_env, run_skill_script, repo):
    stub_env.respond("courses show", {}, exit=1, stderr="Error: course 1 not found")
    r = run_skill_script(SKILL, SCRIPT, "plan", "--course", "1", cwd=repo)
    assert r.returncode == 2
    assert "not found" in r.stderr


def test_links_reports_stale_course_ids(stub_env, run_skill_script, repo):
    (repo / "_variables.yaml").write_text(
        "canvas:\n"
        "  course: https://canvas.test/courses/83356\n"
        "  quiz: https://canvas.test/courses/83356/quizzes/1\n"
        "  new: https://canvas.test/courses/90001/pages/x\n"
        "web: https://example.com\n",
        encoding="utf-8",
    )
    r = run_skill_script(SKILL, SCRIPT, "links", "--course", "90001", cwd=repo)
    assert r.returncode == 0, r.stderr
    assert "2 link(s) point to other courses" in r.stdout
    assert "83356" in r.stdout
    assert stub_env.calls() == []


def test_apply_ignores_gradebook_logs_but_not_other_logs(
    stub_env, run_skill_script, repo
):
    _canvas(stub_env)
    stub_env.respond("config init", {})
    r = run_skill_script(
        SKILL, SCRIPT, "apply", "--course", "90001", "--confirm", "WRITE", cwd=repo
    )
    assert r.returncode == 0, r.stderr
    lines = (repo / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "dauber/logs/gradebook/" in lines
    assert "dauber/logs/" not in lines  # other audit logs are meant to be committed


def test_legacy_setup_log_is_moved(stub_env, run_skill_script, repo):
    _canvas(stub_env)
    stub_env.respond("config init", {})
    (repo / "dauber").mkdir()
    (repo / "dauber" / "setup-log.jsonl").write_text(
        '{"course": 1}\n', encoding="utf-8"
    )
    r = run_skill_script(
        SKILL, SCRIPT, "apply", "--course", "90001", "--confirm", "WRITE", cwd=repo
    )
    assert r.returncode == 0, r.stderr
    assert not (repo / "dauber" / "setup-log.jsonl").exists()
    lines = (repo / "dauber" / "logs" / "setup.jsonl").read_text("utf-8").splitlines()
    assert json.loads(lines[0]) == {"course": 1}
    assert json.loads(lines[-1])["course"] == 90001
