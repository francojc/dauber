"""Tests for .agents/skills/dauber/scripts/context.py audit-log reporting."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.skills.conftest import SKILLS

SCRIPT = SKILLS / "dauber" / "scripts" / "context.py"
pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "dauber").mkdir(parents=True)
    (root / "dauber" / "config.toml").write_text("canvas_course_id = 1\n", "utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def _run(root: Path, stub_env) -> dict:
    out = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--json", "--base", str(root)],
        env=stub_env.env, capture_output=True, text=True, check=False,
    )  # fmt: skip
    return json.loads(out.stdout)


def test_reports_logs_dir_without_creating_it(tmp_path, stub_env):
    root = _project(tmp_path)
    report = _run(root, stub_env)
    assert report["logs_dir"] == str(root / "dauber" / "logs")
    assert report["warnings"] == []
    assert not (root / "dauber" / "logs").exists()


def test_warns_when_gradebook_logs_not_ignored(tmp_path, stub_env):
    root = _project(tmp_path)
    (root / "dauber" / "logs" / "gradebook").mkdir(parents=True)
    report = _run(root, stub_env)
    assert any("not gitignored" in w for w in report["warnings"])


def test_no_warning_when_gradebook_logs_ignored(tmp_path, stub_env):
    root = _project(tmp_path)
    (root / "dauber" / "logs" / "gradebook").mkdir(parents=True)
    (root / ".gitignore").write_text("dauber/logs/gradebook/\n", "utf-8")
    assert _run(root, stub_env)["warnings"] == []


def _skills_manifest(root: Path, version: str) -> None:
    d = root / ".agents" / "skills"
    d.mkdir(parents=True)
    (d / ".dauber-skills.json").write_text(
        json.dumps({"dauber_version": version, "skills": {}}), "utf-8"
    )


def test_skills_version_reported_and_older_warns(tmp_path, stub_env):
    root = _project(tmp_path)
    _skills_manifest(root, "0.1.18")
    bindir = Path(stub_env.env["PATH"].split(":")[0])
    (bindir / "dauber").write_text("#!/bin/sh\necho 'dauber 0.1.19'\n", "utf-8")
    report = _run(root, stub_env)
    assert report["skills"] == {
        "installed_version": "0.1.18",
        "dauber_version": "0.1.19",
    }
    assert any("run `dauber skills install`" in w for w in report["warnings"])


def test_skills_current_no_warning(tmp_path, stub_env):
    root = _project(tmp_path)
    _skills_manifest(root, "0.1.19")
    bindir = Path(stub_env.env["PATH"].split(":")[0])
    (bindir / "dauber").write_text("#!/bin/sh\necho 'dauber 0.1.19'\n", "utf-8")
    report = _run(root, stub_env)
    assert report["warnings"] == []


def test_skills_absent_skips_version_call(tmp_path, stub_env):
    root = _project(tmp_path)
    report = _run(root, stub_env)
    assert report["skills"] == {"installed_version": None, "dauber_version": None}
    assert stub_env.calls() == []


def test_skills_found_at_git_root_without_config(tmp_path, stub_env):
    root = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    _skills_manifest(root, "0.1.18")
    bindir = Path(stub_env.env["PATH"].split(":")[0])
    (bindir / "dauber").write_text("#!/bin/sh\necho 'dauber 0.1.19'\n", "utf-8")
    report = _run(root, stub_env)
    assert report["skills"]["installed_version"] == "0.1.18"
