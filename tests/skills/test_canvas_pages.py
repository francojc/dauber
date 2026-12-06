"""Tests for .agents/skills/canvas-pages/scripts/page.py (stubbed)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

SKILL = "canvas-pages"
SCRIPT = "page.py"
LEGACY_LOG = ".canvas-pages.jsonl"
LOG = "dauber/logs/pages.jsonl"


@pytest.fixture()
def course(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "dauber").mkdir(parents=True)
    (root / "dauber" / "config.toml").write_text(
        "canvas_course_id = 23788\n", encoding="utf-8"
    )
    (root / "paginas").mkdir()
    return root


def _md(course: Path, name: str = "guia.md", title: str = "Guía de estudio") -> Path:
    path = course / "paginas" / name
    path.write_text(
        f'# {title}\n\nPrimer "párrafo" con $HOME.\n\nSegundo párrafo.\n',
        encoding="utf-8",
    )
    return path


def _page(**extra: object) -> dict:
    return {
        "page_id": 700,
        "url": "guia-de-estudio",
        "title": "Guía de estudio",
        "published": False,
        "updated_at": "2026-12-03T19:00:00Z",
        "html_url": "https://canvas.test/courses/23788/pages/guia-de-estudio",
        **extra,
    }


def _log(course: Path) -> list[dict]:
    path = course / LOG
    return [json.loads(x) for x in path.read_text("utf-8").splitlines()]


def _writes(stub_env) -> list[list[str]]:
    return [
        c["argv"]
        for c in stub_env.calls()
        if any(w in c["argv"] for w in ("create", "update"))
    ]


def test_preview_new_page_no_writes(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [])
    r = run_skill_script(SKILL, SCRIPT, str(_md(course)), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "Action:   CREATE" in r.stdout
    assert "Title:    Guía de estudio" in r.stdout
    assert "<p>Segundo párrafo.</p>" in r.stdout
    assert "unpublished" in r.stdout
    assert _writes(stub_env) == []


def test_apply_requires_confirm_before_any_call(stub_env, run_skill_script, course):
    r = run_skill_script(SKILL, SCRIPT, str(_md(course)), "--apply", cwd=course)
    assert r.returncode == 2
    assert "--confirm APPLY" in r.stderr
    assert stub_env.calls() == []


def test_create_uses_body_file_and_logs(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    src = _md(course)
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    [argv] = _writes(stub_env)
    assert argv[2:4] == ["pages", "create"]
    assert "--body" not in argv
    assert "--publish" not in argv
    create = [c for c in stub_env.calls() if "create" in c["argv"]][0]
    assert '<p>Primer "párrafo" con $HOME.</p>' in create["body_file_content"]
    [rec] = _log(course)
    assert rec["action"] == "create"
    assert rec["page_id"] == 700
    assert rec["slug"] == "guia-de-estudio"
    assert rec["source"] == "paginas/guia.md"


def test_logged_page_is_updated_not_duplicated(stub_env, run_skill_script, course):
    src = _md(course)
    (course / "paginas" / LEGACY_LOG).write_text(
        json.dumps({"source": "guia.md", "course": "23788", "page_id": 700,
                    "slug": "guia-de-estudio", "sha": "old"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    stub_env.respond("pages show", {**_page(), "body_html": "<link x><p>viejo</p>"})
    stub_env.respond("pages update", _page())
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "Action:   UPDATE guia-de-estudio" in r.stdout
    assert "\n-viejo\n" in r.stdout
    assert "\n+Segundo párrafo.\n" in r.stdout
    [argv] = _writes(stub_env)
    assert argv[2:4] == ["pages", "update"]
    assert "guia-de-estudio" in argv
    assert _log(course)[-1]["action"] == "update"


def test_unchanged_page_is_skipped(stub_env, run_skill_script, course):
    src = _md(course)
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    created_html = [c for c in stub_env.calls() if "create" in c["argv"]][0][
        "body_file_content"
    ]
    stub_env.respond(
        "pages show", {**_page(), "body_html": "<link rel=x>" + created_html}
    )
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "Action:   NONE" in r.stdout
    assert len(_writes(stub_env)) == 1


def test_remote_title_match_requires_adopt(stub_env, run_skill_script, course):
    """A same-title page not in the log is never silently overwritten."""
    stub_env.respond("pages list", [_page()])
    r = run_skill_script(
        SKILL, SCRIPT, str(_md(course)), "--apply", "--confirm", "APPLY", cwd=course
    )
    assert r.returncode == 2
    assert "--adopt" in r.stderr
    assert _writes(stub_env) == []


def test_adopt_updates_existing_page(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [_page()])
    stub_env.respond("pages show", {**_page(), "body_html": "<p>old</p>"})
    stub_env.respond("pages update", _page())
    r = run_skill_script(
        SKILL, SCRIPT, str(_md(course)), "--adopt", "guia-de-estudio",
        "--apply", "--confirm", "APPLY", cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    [argv] = _writes(stub_env)
    assert argv[2:4] == ["pages", "update"]


def test_publish_flag_passed(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page(published=True))
    r = run_skill_script(
        SKILL, SCRIPT, str(_md(course)), "--publish",
        "--apply", "--confirm", "APPLY", cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    assert "--publish" in _writes(stub_env)[0]
    assert "published (students can see it)" in r.stdout


def test_module_placement_added_once(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    stub_env.respond("modules items", [])  # items list → empty
    r = run_skill_script(
        SKILL, SCRIPT, str(_md(course)), "--module", "55",
        "--apply", "--confirm", "APPLY", cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    item_calls = [c["argv"] for c in stub_env.calls() if "items" in c["argv"]]
    creates = [a for a in item_calls if "create" in a]
    assert len(creates) == 1
    argv = creates[0]
    assert argv[argv.index("--type") + 1] == "Page"
    assert argv[argv.index("--page-url") + 1] == "guia-de-estudio"
    assert "--publish" not in argv


def test_module_placement_skipped_when_present(stub_env, run_skill_script, course):
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    stub_env.respond(
        "modules items", [{"id": 1, "type": "Page", "page_url": "guia-de-estudio"}]
    )
    r = run_skill_script(
        SKILL, SCRIPT, str(_md(course)), "--module", "55",
        "--apply", "--confirm", "APPLY", cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    assert "already in module 55" in r.stdout
    assert not any(
        "create" in c["argv"] and "items" in c["argv"] for c in stub_env.calls()
    )


def test_html_source_passes_through(stub_env, run_skill_script, course):
    src = course / "paginas" / "tabla.html"
    src.write_text("<h2>Tabla</h2><table><tr><td>1</td></tr></table>", encoding="utf-8")
    stub_env.respond("pages list", [])
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--title", "Tabla de notas", cwd=course
    )
    assert r.returncode == 0, r.stderr
    assert "<table><tr><td>1</td></tr></table>" in r.stdout


def test_qmd_rejected_with_hint(stub_env, run_skill_script, course):
    src = course / "paginas" / "x.qmd"
    src.write_text("# x\n", encoding="utf-8")
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 2
    assert "quarto render" in r.stderr


def test_markdown_without_heading_needs_title(stub_env, run_skill_script, course):
    src = course / "paginas" / "sin.md"
    src.write_text("Solo texto.\n", encoding="utf-8")
    r = run_skill_script(SKILL, SCRIPT, str(src), cwd=course)
    assert r.returncode == 2
    assert "--title" in r.stderr


def test_adopt_unchanged_page_still_logs(stub_env, run_skill_script, course):
    src = _md(course)
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    run_skill_script(
        SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
    )
    html = [c for c in stub_env.calls() if "create" in c["argv"]][0][
        "body_file_content"
    ]
    (course / LOG).unlink()
    stub_env.respond("pages show", {**_page(), "body_html": html})
    r = run_skill_script(
        SKILL, SCRIPT, str(src), "--adopt", "guia-de-estudio",
        "--apply", "--confirm", "APPLY", cwd=course,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    assert "Action:   NONE" in r.stdout
    [rec] = _log(course)
    assert rec["action"] == "adopt"
    assert rec["page_id"] == 700


# -- v0.1.18: shared dauber/logs/ folder --


def test_preview_writes_no_log_even_with_legacy_log(stub_env, run_skill_script, course):
    (course / "paginas" / LEGACY_LOG).write_text(
        json.dumps({"source": "guia.md", "course": "23788", "page_id": 700,
                    "slug": "guia-de-estudio"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    stub_env.respond("pages show", {**_page(), "body_html": "<p>x</p>"})
    r = run_skill_script(SKILL, SCRIPT, str(_md(course)), cwd=course)
    assert r.returncode == 0, r.stderr
    assert "UPDATE guia-de-estudio" in r.stdout
    assert not (course / "dauber" / "logs").exists()


def test_legacy_log_migrated_once_on_first_write(stub_env, run_skill_script, course):
    legacy = course / "paginas" / LEGACY_LOG
    legacy.write_text(
        json.dumps({"source": "guia.md", "course": "23788", "page_id": 700,
                    "slug": "guia-de-estudio"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    stub_env.respond("pages show", {**_page(), "body_html": "<p>viejo</p>"})
    stub_env.respond("pages update", _page())
    args = (str(_md(course)), "--apply", "--confirm", "APPLY")
    assert run_skill_script(SKILL, SCRIPT, *args, cwd=course).returncode == 0
    records = _log(course)
    assert records[0]["migrated_from"] == "paginas/" + LEGACY_LOG
    assert records[1]["source"] == "paginas/guia.md"  # converted from "guia.md"
    assert records[-1]["action"] == "update"
    assert legacy.exists()  # never deleted
    first_count = len(records)
    # Second write: legacy is not imported again.
    stub_env.respond("pages show", {**_page(), "body_html": "<p>otra vez</p>"})
    assert run_skill_script(SKILL, SCRIPT, *args, cwd=course).returncode == 0
    assert sum(1 for r in _log(course) if "migrated_from" in r) == 1
    assert len(_log(course)) == first_count + 1


def test_same_filename_in_two_folders_do_not_collide(
    stub_env, run_skill_script, course
):
    stub_env.respond("pages list", [])
    stub_env.respond("pages create", _page())
    other = course / "otra"
    other.mkdir()
    (other / "guia.md").write_text("# Otra guía\n\nTexto.\n", encoding="utf-8")
    for src in (_md(course), other / "guia.md"):
        r = run_skill_script(
            SKILL, SCRIPT, str(src), "--apply", "--confirm", "APPLY", cwd=course
        )
        assert r.returncode == 0, r.stderr
    sources = [r["source"] for r in _log(course)]
    assert sources == ["paginas/guia.md", "otra/guia.md"]
    creates = [c for c in stub_env.calls() if "create" in c["argv"]]
    assert len(creates) == 2  # second file did not reuse the first file's page
