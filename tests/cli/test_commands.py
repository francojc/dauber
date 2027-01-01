"""Tests for the deprecated `dauber commands install` alias."""

from __future__ import annotations

import re
from pathlib import Path
from unittest.mock import patch

import pytest
from click import unstyle
from typer.testing import CliRunner

from dauber.cli.app import app

runner = CliRunner()


@pytest.fixture
def course(tmp_path: Path, monkeypatch) -> Path:
    src = tmp_path / "bundle" / "dauber"
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text("---\nname: dauber\n---\nbody\n")
    project = tmp_path / "course"
    (project / ".git").mkdir(parents=True)
    monkeypatch.chdir(project)
    home = tmp_path / "home"
    home.mkdir()
    with (
        patch("dauber.core.skills.bundled_skills_root", return_value=src.parent),
        patch("pathlib.Path.home", return_value=home),
    ):
        yield project


def test_pi_maps_to_skills_install(course):
    result = runner.invoke(app, ["commands", "install", "--pi"])
    assert result.exit_code == 0, result.output
    assert "deprecated" in result.stderr
    assert (course / ".agents" / "skills" / "dauber" / "SKILL.md").is_file()
    assert not (course / ".pi").exists()


@pytest.mark.parametrize(
    "args",
    [[], ["--local"], ["--pi", "--global"]],
    ids=["claude-default", "claude-local", "pi-global"],
)
def test_retired_targets_exit_with_pointer(course, args, tmp_path):
    result = runner.invoke(app, ["commands", "install", *args])
    assert result.exit_code == 1
    assert "dauber skills install" in result.stderr
    assert not (course / ".agents").exists()
    assert not (tmp_path / "home" / ".claude").exists()
    assert not (tmp_path / "home" / ".pi").exists()


def test_hidden_from_top_level_help():
    result = runner.invoke(app, ["--help"])
    listed = re.findall(r"^│ (\w+) ", unstyle(result.output), re.MULTILINE)
    assert "skills" in listed
    assert "commands" not in listed
