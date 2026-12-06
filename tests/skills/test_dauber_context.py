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
