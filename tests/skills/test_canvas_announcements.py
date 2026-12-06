"""Tests for .agents/skills/canvas-announcements/scripts/announcement.py (stubbed)."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

SKILL = "canvas-announcements"
SCRIPT = "announcement.py"
FUTURE = "2099-01-05T08:00:00-05:00"


@pytest.fixture()
def course(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "dauber").mkdir(parents=True)
    (root / "dauber" / "config.toml").write_text(
        'canvas_course_id = 23788\ncourse_code = "SBX"\nfeedback_language = "Spanish"\n',
        encoding="utf-8",
    )
    (root / "_anuncios").mkdir()
    return root


def _source(course: Path, name: str = "2099-01-05-semana.md") -> Path:
    path = course / "_anuncios" / name
    path.write_text(
        '## Semana 1\n\nHola, "clase" – $HOME `x`.\n\nSegundo párrafo.\n',
        encoding="utf-8",
    )
    return path


def _created(**extra: object) -> dict:
    return {
        "id": 501,
        "title": "Semana 1",
        "published": True,
        "is_announcement": True,
        "delayed_post_at": None,
        "lock_at": None,
        "html_url": "https://canvas.test/courses/23788/discussion_topics/501",
        **extra,
    }


def test_preview_makes_no_canvas_calls(stub_env, run_skill_script, course):
    src = _source(course)
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "Title:    Semana 1" in r.stdout
    assert "<p>Segundo párrafo.</p>" in r.stdout
    assert "Posts:    immediately on publish" in r.stdout
    assert stub_env.calls() == []


def test_publish_requires_confirm_before_any_call(stub_env, run_skill_script, course):
    r = run_skill_script(SKILL, SCRIPT, str(_source(course)), "--publish", cwd=course)
    assert r.returncode == 2
    assert "--confirm PUBLISH" in r.stderr
    assert stub_env.calls() == []


def test_publish_uses_message_file_and_logs(stub_env, run_skill_script, course):
    stub_env.respond("discussions list", [])
    stub_env.respond("discussions create", _created())
    src = _source(course)
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--publish", "--confirm", "PUBLISH", cwd=course
    )
    assert r.returncode == 0, r.stderr
    create = [c for c in stub_env.calls() if "create" in c["argv"]][0]
    assert "--message" not in create["argv"]
    assert "--message-file" in create["argv"]
    assert '<p>Hola, "clase" – $HOME `x`.</p>' in create["message_file_content"]
    assert "--delayed-post-at" not in create["argv"]
    assert create["argv"][create["argv"].index("--course") + 1] == "23788"

    log = (course / "dauber" / "logs" / "announcements.jsonl").read_text("utf-8")
    record = json.loads(log.splitlines()[-1])
    assert record["id"] == 501
    assert record["post_at"] is None
    assert record["html_url"].endswith("/501")


def test_publish_scheduled(stub_env, run_skill_script, course):
    stub_env.respond("discussions list", [])
    stub_env.respond(
        "discussions create", _created(delayed_post_at="2099-01-05T13:00:00Z")
    )
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)),
        "--post-at", FUTURE, "--lock-at", "2099-01-12T08:00:00-05:00",
        "--publish", "--confirm", "PUBLISH",
        cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    assert "Posts:    2099-01-05" in r.stdout
    assert "scheduled" in r.stdout.lower()
    create = [c for c in stub_env.calls() if "create" in c["argv"]][0]
    argv = create["argv"]
    assert argv[argv.index("--delayed-post-at") + 1] == FUTURE
    assert argv[argv.index("--lock-at") + 1] == "2099-01-12T08:00:00-05:00"
    record = json.loads(
        (course / "dauber" / "logs" / "announcements.jsonl").read_text("utf-8")
    )
    assert record["post_at"] == "2099-01-05T13:00:00Z"


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("next monday", "ISO 8601"),
        ("2099-01-05T08:00:00", "offset"),
        ("2000-01-01T08:00:00-05:00", "in the past"),
    ],
)
def test_post_at_validation(stub_env, run_skill_script, course, value, message):
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)), "--post-at", value, cwd=course
    )
    assert r.returncode == 2
    assert message in r.stderr
    assert stub_env.calls() == []


def test_lock_before_post_rejected(stub_env, run_skill_script, course):
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)),
        "--post-at", FUTURE, "--lock-at", "2099-01-01T08:00:00-05:00",
        cwd=course,
    )  # fmt: skip
    assert r.returncode == 2
    assert "--lock-at" in r.stderr


def test_post_at_from_filename_date(stub_env, run_skill_script, course):
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)), "--post-at", "filename@08:00", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "Posts:    2099-01-05 08:00" in r.stdout


def test_remote_duplicate_blocks_publish(stub_env, run_skill_script, course):
    stub_env.respond(
        "discussions list", [{"id": 9, "title": "semana 1", "posted_at": "x"}]
    )
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)), "--publish", "--confirm", "PUBLISH",
        cwd=course,
    )  # fmt: skip
    assert r.returncode == 2
    assert "duplicate" in r.stderr
    assert not any("create" in c["argv"] for c in stub_env.calls())


def test_scheduled_remote_duplicate_detected(stub_env, run_skill_script, course):
    """Canvas sets posted_at at creation even when delayed; label as scheduled."""
    stub_env.respond(
        "discussions list",
        [{"id": 9, "title": "Semana 1", "posted_at": "2026-12-03T18:59:04Z",
          "delayed_post_at": "2099-01-05T13:00:00Z"}],
    )  # fmt: skip
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)), "--check-remote", cwd=course
    )
    assert r.returncode == 0
    assert "scheduled 2099-01-05T13:00:00Z" in r.stdout


def test_publish_failure_reports_last_stderr_line(stub_env, run_skill_script, course):
    stub_env.respond("discussions list", [])
    stub_env.respond(
        "discussions create", {}, exit=1, stderr="Error: Canvas base URL not set."
    )
    r = run_skill_script(
        SKILL, SCRIPT, str(_source(course)), "--publish", "--confirm", "PUBLISH",
        cwd=course,
    )  # fmt: skip
    assert r.returncode == 2
    assert "Canvas base URL not set" in r.stderr
    assert not (course / "dauber" / "logs" / "announcements.jsonl").exists()


def test_past_dated_source_warns(stub_env, run_skill_script, course):
    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    src = _source(course, f"{yesterday}-tarde.md")
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 0
    assert "before today" in r.stdout


def test_legacy_announcement_log_still_flags_prior_publish(
    stub_env, run_skill_script, course
):
    src = _source(course)
    (course / "_anuncios" / ".canvas-announcements.jsonl").write_text(
        json.dumps({"source": src.name, "published_at": "2026-12-01T09:00:00-05:00",
                    "id": 7, "sha": "old"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "already published from this file on 2026-12-01" in r.stdout
    assert not (course / "dauber" / "logs").exists()  # preview writes nothing


def test_publish_migrates_legacy_log(stub_env, run_skill_script, course):
    src = _source(course)
    legacy = course / "_anuncios" / ".canvas-announcements.jsonl"
    legacy.write_text(
        json.dumps({"source": "2098-01-01-vieja.md", "id": 1, "sha": "a"}) + "\n",
        encoding="utf-8",
    )
    stub_env.respond("discussions list", [])
    stub_env.respond("discussions create", _created())
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--publish", "--confirm", "PUBLISH", cwd=course
    )
    assert r.returncode == 0, r.stderr
    lines = [
        json.loads(x)
        for x in (course / "dauber" / "logs" / "announcements.jsonl")
        .read_text("utf-8")
        .splitlines()
    ]
    assert "migrated_from" in lines[0]
    assert lines[1]["source"] == "_anuncios/2098-01-01-vieja.md"
    assert lines[-1]["source"] == "_anuncios/2099-01-05-semana.md"
    assert legacy.exists()
