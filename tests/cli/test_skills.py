"""Tests for dauber.cli.skills (`dauber skills install|status`)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from dauber.cli.app import app

runner = CliRunner()


def _skill(root: Path, name: str) -> None:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\n---\nbody\n")


@pytest.fixture
def env(tmp_path: Path, monkeypatch):
    src = tmp_path / "bundle"
    _skill(src, "dauber")
    _skill(src, "canvas-pages")
    course = tmp_path / "course"
    (course / "dauber").mkdir(parents=True)
    (course / "dauber" / "config.toml").write_text("")
    (course / "notes").mkdir()
    monkeypatch.chdir(course / "notes")
    home = tmp_path / "home"
    home.mkdir()
    with (
        patch("dauber.core.skills.bundled_skills_root", return_value=src),
        patch("dauber.cli.skills.__version__", "0.1.19"),
        patch("pathlib.Path.home", return_value=home),
    ):
        yield {"src": src, "course": course.resolve(), "home": home}


def test_install_into_project_root_from_subdir(env):
    result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code == 0, result.output
    dst = env["course"] / ".agents" / "skills"
    assert (dst / "dauber" / "SKILL.md").is_file()
    assert (dst / ".dauber-skills.json").is_file()
    assert "new install" in result.output
    assert "Commit .agents/skills/" in result.output
    assert not (env["course"] / ".claude").exists()
    assert not (env["home"] / ".pi").exists()


def test_second_install_reports_up_to_date(env):
    runner.invoke(app, ["skills", "install"])
    result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code == 0
    assert "up to date" in result.output
    assert "Commit .agents/skills/" not in result.output


def test_dry_run_writes_nothing(env):
    result = runner.invoke(app, ["skills", "install", "--dry-run"])
    assert result.exit_code == 0
    assert "Dry run" in result.output
    assert not (env["course"] / ".agents").exists()


def test_claude_flag_links(env):
    result = runner.invoke(app, ["skills", "install", "--claude"])
    assert result.exit_code == 0, result.output
    assert (env["course"] / ".claude" / "skills" / "dauber").is_symlink()
    assert "Claude links created: 2" in result.output


def test_local_edit_blocks_with_exit_1(env):
    runner.invoke(app, ["skills", "install"])
    f = env["course"] / ".agents" / "skills" / "dauber" / "SKILL.md"
    f.write_text("edited")
    with patch("dauber.cli.skills.__version__", "0.1.20"):
        result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code == 1
    assert "edited locally" in result.output
    assert f.read_text() == "edited"
    with patch("dauber.cli.skills.__version__", "0.1.20"):
        result = runner.invoke(app, ["skills", "install", "--force"])
    assert result.exit_code == 0
    assert f.read_text() != "edited"


def test_refuses_to_install_into_source_tree(env):
    with patch(
        "dauber.core.skills.bundled_skills_root",
        return_value=env["course"] / ".agents" / "skills",
    ):
        _skill(env["course"] / ".agents" / "skills", "dauber")
        result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code == 1
    assert "own skill source" in result.output


def test_dir_option_must_exist(env, tmp_path):
    result = runner.invoke(app, ["skills", "install", "--dir", str(tmp_path / "nope")])
    assert result.exit_code == 1


def test_status_json_and_legacy(env):
    _skill(env["home"] / ".pi" / "agent" / "skills", "canvas-pages")
    _skill(env["course"] / ".pi" / "skills", "course-setup")  # retired name
    runner.invoke(app, ["skills", "install"])
    result = runner.invoke(app, ["--format", "json", "skills", "status"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["installed_version"] == "0.1.19"
    assert data["skills"]["dauber"]["state"] == "current"
    assert (
        str(env["course"] / ".pi" / "skills" / "course-setup") in data["legacy_copies"]
    )
    assert any(
        p.endswith(".pi/agent/skills/canvas-pages") for p in data["legacy_copies"]
    )


def test_status_table_suggests_install(env):
    result = runner.invoke(app, ["skills", "status"])
    assert result.exit_code == 0
    assert "(not installed)" in result.output
    assert "dauber skills install" in result.output


# --- stale-skill notice on other commands ------------------------------------


def _manifest(course: Path, version: str) -> None:
    d = course / ".agents" / "skills"
    d.mkdir(parents=True, exist_ok=True)
    (d / ".dauber-skills.json").write_text(
        json.dumps({"dauber_version": version, "skills": {}})
    )


@pytest.fixture
def check_env(env, monkeypatch, tmp_path):
    monkeypatch.delenv("DAUBER_NO_SKILL_CHECK", raising=False)
    monkeypatch.setattr("dauber.cli.app.__version__", "0.1.20")
    monkeypatch.setattr("sys.argv", ["dauber", "pages", "list"])
    monkeypatch.setattr(
        "dauber.core.config_files.GLOBAL_CONFIG_PATH", tmp_path / "xdg" / "config.toml"
    )
    return env


def _notice(args=("modules", "list", "--help")) -> tuple[str, str]:
    # --help after the subcommand exits before any Canvas call; the root
    # callback has already run. sys.argv is patched separately.
    result = runner.invoke(app, list(args))
    return result.stdout, result.stderr


def test_notice_when_skills_older(check_env):
    _manifest(check_env["course"], "0.1.19")
    out, err = _notice()
    assert "repo skills are from dauber 0.1.19, this is 0.1.20" in err
    assert "repo skills" not in out


def test_notice_when_skills_newer(check_env):
    _manifest(check_env["course"], "0.2.0")
    _, err = _notice()
    assert "upgrade dauber" in err


def test_no_notice_when_current_or_absent(check_env):
    _, err = _notice()
    assert "dauber:" not in err
    _manifest(check_env["course"], "0.1.20")
    _, err = _notice()
    assert "dauber:" not in err


def test_notice_for_legacy_pi_copies(check_env):
    _skill(check_env["course"] / ".pi" / "skills", "dauber")
    _skill(check_env["course"] / ".pi" / "skills", "my-own")
    _, err = _notice()
    assert "old dauber skills in .pi/skills/" in err
    assert "(dauber)" in err


def test_notice_skipped_for_help_and_skills_and_config(check_env, monkeypatch):
    _manifest(check_env["course"], "0.1.19")
    monkeypatch.setattr("sys.argv", ["dauber", "pages", "--help"])
    assert "repo skills" not in _notice()[1]
    monkeypatch.setattr("sys.argv", ["dauber", "skills", "status"])
    assert "repo skills" not in _notice(("skills", "status"))[1]
    assert "repo skills" not in _notice(("config", "show"))[1]


def test_notice_opt_out_env(check_env, monkeypatch):
    _manifest(check_env["course"], "0.1.19")
    monkeypatch.setenv("DAUBER_NO_SKILL_CHECK", "1")
    assert "repo skills" not in _notice()[1]


def test_notice_opt_out_local_config(check_env):
    _manifest(check_env["course"], "0.1.19")
    (check_env["course"] / "dauber" / "config.toml").write_text("skill_check = false\n")
    assert "repo skills" not in _notice()[1]


def test_notice_for_corrupt_manifest_gives_working_remedy(check_env):
    _manifest(check_env["course"], "0.1.19")
    path = check_env["course"] / ".agents" / "skills" / ".dauber-skills.json"
    path.write_text("{broken")
    _, err = _notice()
    assert "manifest is unreadable" in err
    assert "`dauber skills install --force`" in err
    assert "overwrites local edits" in err


def test_install_with_corrupt_manifest_explains_and_force_recovers(env):
    runner.invoke(app, ["skills", "install"])
    dst = env["course"] / ".agents" / "skills"
    manifest = dst / ".dauber-skills.json"
    manifest.write_text("{broken")
    edited = dst / "dauber" / "SKILL.md"
    edited.write_text("my edit\n")

    result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code == 1
    assert "unreadable manifest" in result.stderr
    assert "--force" in result.stderr
    assert "new install" not in result.output
    assert edited.read_text() == "my edit\n"
    assert manifest.read_text() == "{broken"

    result = runner.invoke(app, ["skills", "install", "--force"])
    assert result.exit_code == 0, result.output
    assert json.loads(manifest.read_text())["dauber_version"] == "0.1.19"
    assert runner.invoke(app, ["skills", "install"]).exit_code == 0
