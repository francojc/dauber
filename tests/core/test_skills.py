"""Tests for dauber.core.skills (repo-local skill install)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from dauber.core import skills as sk


def _skill(root: Path, name: str, body: str = "body") -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\n{body}\n")
    return d


@pytest.fixture
def src(tmp_path: Path) -> Path:
    root = tmp_path / "src"
    _skill(root, "dauber")
    helper = _skill(root, "canvas-pages") / "scripts"
    helper.mkdir()
    (helper / "page.py").write_text("print('x')\n")
    (helper / "page.py").chmod(0o755)
    (helper / "__pycache__").mkdir()
    (helper / "__pycache__" / "page.cpython-311.pyc").write_bytes(b"\0")
    return root


@pytest.fixture
def project(tmp_path: Path) -> Path:
    p = tmp_path / "course"
    p.mkdir()
    return p


def _install(src: Path, project: Path, version="0.1.19", claude=False, force=False):
    plan = sk.plan_install(src, project, version, force=force)
    links = sk.apply_install(plan, claude)
    return plan, links


def _actions(plan: sk.InstallPlan) -> dict[str, str]:
    return {a.name: a.action for a in plan.actions}


# --- frontmatter stamp -------------------------------------------------------


def test_stamp_adds_metadata_block():
    out = sk.stamp_version("---\nname: x\n---\nbody\n", "0.1.19")
    assert out == '---\nname: x\nmetadata:\n  dauber-version: "0.1.19"\n---\nbody\n'


def test_stamp_reuses_existing_metadata_and_replaces_old_stamp():
    text = '---\nname: x\nmetadata:\n  dauber-version: "0.1.0"\n  other: y\n---\nb\n'
    out = sk.stamp_version(text, "0.2.0")
    assert out.count("dauber-version") == 1
    assert '  dauber-version: "0.2.0"\n  other: y' in out


def test_stamp_leaves_text_without_frontmatter():
    assert sk.stamp_version("# no frontmatter\n", "1") == "# no frontmatter\n"


# --- project root ------------------------------------------------------------


def test_project_root_prefers_dauber_config(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    course = tmp_path / "courses" / "spa"
    (course / "dauber").mkdir(parents=True)
    (course / "dauber" / "config.toml").write_text("")
    deep = course / "a" / "b"
    deep.mkdir(parents=True)
    assert sk.find_project_root(deep) == course.resolve()


def test_project_root_falls_back_to_git_root(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    deep = tmp_path / "x"
    deep.mkdir()
    assert sk.find_project_root(deep) == tmp_path.resolve()


# --- install / upgrade -------------------------------------------------------


def test_fresh_install_copies_stamps_and_records(src, project):
    plan, _ = _install(src, project)
    assert _actions(plan) == {"canvas-pages": "add", "dauber": "add"}
    dst = project / ".agents" / "skills"
    assert 'dauber-version: "0.1.19"' in (dst / "dauber" / "SKILL.md").read_text()
    script = dst / "canvas-pages" / "scripts" / "page.py"
    assert script.is_file() and os.access(script, os.X_OK)
    assert not (dst / "canvas-pages" / "scripts" / "__pycache__").exists()
    manifest = json.loads((dst / ".dauber-skills.json").read_text())
    assert manifest["dauber_version"] == "0.1.19"
    assert manifest["skills"]["dauber"] == sk.hash_installed(dst / "dauber")
    # Source tree is never stamped.
    assert "dauber-version" not in (src / "dauber" / "SKILL.md").read_text()


def test_reinstall_same_version_is_noop(src, project):
    _install(src, project)
    mpath = sk.manifest_path(project)
    before = mpath.read_text()
    plan, _ = _install(src, project)
    assert set(_actions(plan).values()) == {"unchanged"}
    assert mpath.read_text() == before  # not rewritten


def test_upgrade_updates_unmodified_and_removes_dropped(src, project):
    _skill(src, "old-skill")
    _install(src, project, version="0.1.19")
    shutil.rmtree(src / "old-skill")
    (src / "dauber" / "SKILL.md").write_text("---\nname: dauber\n---\nnew body\n")
    plan, _ = _install(src, project, version="0.1.20")
    acts = _actions(plan)
    assert acts["dauber"] == "update"
    assert acts["canvas-pages"] == "update"  # version stamp changed
    assert acts["old-skill"] == "remove"
    dst = project / ".agents" / "skills"
    assert not (dst / "old-skill").exists()
    assert "new body" in (dst / "dauber" / "SKILL.md").read_text()
    manifest = sk.read_manifest(project)
    assert manifest is not None
    assert manifest["dauber_version"] == "0.1.20"
    assert "old-skill" not in manifest["skills"]


def test_local_edit_blocks_without_force(src, project):
    _install(src, project)
    edited = project / ".agents" / "skills" / "dauber" / "SKILL.md"
    edited.write_text(edited.read_text() + "my note\n")
    plan = sk.plan_install(src, project, "0.1.20")
    assert _actions(plan)["dauber"] == "blocked-modified"
    with pytest.raises(ValueError):
        sk.apply_install(plan, False)
    assert "my note" in edited.read_text()

    plan, _ = _install(src, project, version="0.1.20", force=True)
    assert "my note" not in edited.read_text()


def test_edited_dropped_skill_is_kept_without_force(src, project):
    _skill(src, "old-skill")
    _install(src, project)
    shutil.rmtree(src / "old-skill")
    (project / ".agents" / "skills" / "old-skill" / "notes.md").write_text("mine")
    plan = sk.plan_install(src, project, "0.1.20")
    assert _actions(plan)["old-skill"] == "keep-modified"


def test_unmanaged_same_name_blocks_and_user_skills_untouched(src, project):
    dst = project / ".agents" / "skills"
    _skill(dst, "dauber", "someone else's")
    _skill(dst, "my-own-skill")
    plan = sk.plan_install(src, project, "0.1.19")
    assert _actions(plan)["dauber"] == "blocked-unmanaged"
    assert "my-own-skill" not in _actions(plan)

    _install(src, project, force=True)
    assert (dst / "my-own-skill" / "SKILL.md").is_file()
    manifest = sk.read_manifest(project)
    assert manifest is not None
    assert "my-own-skill" not in manifest["skills"]


def test_dropped_and_already_deleted_is_forgotten(src, project):
    _skill(src, "old-skill")
    _install(src, project)
    shutil.rmtree(src / "old-skill")
    shutil.rmtree(project / ".agents" / "skills" / "old-skill")
    plan, _ = _install(src, project, version="0.1.20")
    assert _actions(plan)["old-skill"] == "forget"


# --- Claude links ------------------------------------------------------------


def test_claude_links_are_relative_and_idempotent(src, project):
    _, links = _install(src, project, claude=True)
    assert sorted(links["linked"]) == ["canvas-pages", "dauber"]
    link = project / ".claude" / "skills" / "dauber"
    assert link.is_symlink()
    assert os.readlink(link) == "../../.agents/skills/dauber"
    assert (link / "SKILL.md").is_file()

    _, links = _install(src, project, claude=True)
    assert links["linked"] == [] and sorted(links["ok"]) == ["canvas-pages", "dauber"]


def test_claude_links_sticky_on_upgrade_and_removed_with_skill(src, project):
    _skill(src, "old-skill")
    _install(src, project, claude=True)
    shutil.rmtree(src / "old-skill")
    _skill(src, "new-skill")
    _, links = _install(src, project, version="0.1.20")  # no --claude
    assert links["linked"] == ["new-skill"]
    assert links["unlinked"] == ["old-skill"]
    assert not (project / ".claude" / "skills" / "old-skill").is_symlink()


def test_claude_conflict_is_reported_not_replaced(src, project):
    own = project / ".claude" / "skills" / "dauber"
    own.mkdir(parents=True)
    (own / "SKILL.md").write_text("mine")
    _, links = _install(src, project, claude=True)
    assert links["conflict"] == ["dauber"]
    assert (own / "SKILL.md").read_text() == "mine"


# --- status ------------------------------------------------------------------


def test_status_states(src, project):
    _skill(src, "old-skill")
    _install(src, project, claude=True)
    shutil.rmtree(src / "old-skill")
    _skill(src, "new-skill")
    edited = project / ".agents" / "skills" / "canvas-pages" / "SKILL.md"
    edited.write_text("edited")
    report = sk.skill_status(src, project, "0.1.20")
    states = {n: e["state"] for n, e in report["skills"].items()}
    assert states == {
        "canvas-pages": "modified",
        "dauber": "outdated",
        "new-skill": "not-installed",
        "old-skill": "dropped",
    }
    assert report["installed_version"] == "0.1.19"
    assert report["skills"]["dauber"]["claude"] == "ok"
    assert report["skills"]["new-skill"]["claude"] == "missing"


def test_status_without_install(src, project):
    report = sk.skill_status(src, project, "0.1.19")
    assert report["installed_version"] is None
    assert {e["state"] for e in report["skills"].values()} == {"not-installed"}


def test_malformed_manifest_reported(src, project):
    path = sk.manifest_path(project)
    path.parent.mkdir(parents=True)
    path.write_text("{not json")
    assert "unreadable" in sk.skill_status(src, project, "1")["manifest_error"]


def test_legacy_copies_found(tmp_path: Path, project: Path):
    _skill(project / ".pi" / "skills", "dauber")
    home = tmp_path / "home"
    _skill(home / ".pi" / "agent" / "skills", "canvas-pages")
    _skill(home / ".pi" / "agent" / "skills", "unrelated")
    found = sk.legacy_copies(project, {"dauber", "canvas-pages"}, home)
    assert found == [
        str(project / ".pi" / "skills" / "dauber"),
        str(home / ".pi" / "agent" / "skills" / "canvas-pages"),
    ]


def test_version_tuple():
    assert sk.version_tuple("0.1.19") == (0, 1, 19)
    assert sk.version_tuple("0.2.0rc1") == (0, 2, 0)
    assert sk.version_tuple("0.1.19") < sk.version_tuple("0.2.0")
