"""Repo-local Agent Skills install: source lookup, hashing, manifest, planning.

Skills install into ``<project>/.agents/skills/`` (read by Pi and Codex), with
optional per-skill symlinks in ``<project>/.claude/skills/`` for Claude Code.
A manifest records the dauber version and a hash of every installed skill so
upgrades can replace unmodified skills, remove dropped ones, and refuse to
clobber local edits. Pure file I/O; no Canvas calls.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent.parent
_BUNDLED_SKILLS = _PACKAGE_DIR / "_bundled" / "skills"
_REPO_SKILLS = _PACKAGE_DIR.parent.parent / ".agents" / "skills"

SKILLS_DIR = Path(".agents") / "skills"
CLAUDE_SKILLS_DIR = Path(".claude") / "skills"
LEGACY_PI_DIR = Path(".pi") / "skills"
MANIFEST_NAME = ".dauber-skills.json"
VERSION_KEY = "dauber-version"

# Skills earlier releases shipped and later replaced; used to spot leftovers.
RETIRED_SKILLS = (
    "assignments-create",
    "content-publish",
    "course-setup",
    "discuss-announce",
)

_IGNORED_NAMES = {"__pycache__", ".DS_Store"}
_IGNORED_SUFFIXES = {".pyc"}


def bundled_skills_root() -> Path:
    """Wheel installs ship skills in ``dauber/_bundled/skills``; checkouts use the repo."""
    if _BUNDLED_SKILLS.is_dir():
        return _BUNDLED_SKILLS
    return _REPO_SKILLS


def skill_names(root: Path) -> list[str]:
    """Directory names under *root* that contain a ``SKILL.md``."""
    if not root.is_dir():
        return []
    return sorted(
        d.name for d in root.iterdir() if d.is_dir() and (d / "SKILL.md").is_file()
    )


def find_project_root(start: Path) -> Path | None:
    """Nearest ancestor holding ``dauber/config.toml``, else the git root."""
    start = start.resolve()
    chain = [start, *start.parents]
    for d in chain:
        if (d / "dauber" / "config.toml").is_file():
            return d
    for d in chain:
        if (d / ".git").exists():
            return d
    return None


# ---------------------------------------------------------------------------
# Content, stamping, hashing
# ---------------------------------------------------------------------------


def _ignored(rel: Path) -> bool:
    return (
        any(p in _IGNORED_NAMES for p in rel.parts) or rel.suffix in _IGNORED_SUFFIXES
    )


def _iter_files(skill_dir: Path) -> Iterator[tuple[str, Path]]:
    for path in sorted(skill_dir.rglob("*")):
        rel = path.relative_to(skill_dir)
        if path.is_file() and not _ignored(rel):
            yield rel.as_posix(), path


_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


def stamp_version(text: str, version: str) -> str:
    """Set ``metadata.dauber-version`` in SKILL.md frontmatter.

    ``metadata`` is the Agent Skills spec field for extra string keys. Any
    earlier stamp is replaced; text without frontmatter is returned unchanged.
    """
    m = _FRONTMATTER.match(text)
    if not m:
        return text
    lines = [
        ln
        for ln in m.group(1).split("\n")
        if not ln.strip().startswith(f"{VERSION_KEY}:")
    ]
    stamp = f'  {VERSION_KEY}: "{version}"'
    try:
        i = next(i for i, ln in enumerate(lines) if ln.rstrip() == "metadata:")
        lines.insert(i + 1, stamp)
    except StopIteration:
        lines += ["metadata:", stamp]
    return "---\n" + "\n".join(lines) + "\n---\n" + text[m.end() :]


def rendered_files(src_dir: Path, version: str) -> list[tuple[str, bytes, Path]]:
    """Files as they will be installed: ``(relpath, content, source path)``."""
    out = []
    for rel, path in _iter_files(src_dir):
        data = path.read_bytes()
        if rel == "SKILL.md":
            data = stamp_version(data.decode("utf-8"), version).encode("utf-8")
        out.append((rel, data, path))
    return out


def _digest(items: Iterator[tuple[str, bytes]]) -> str:
    h = hashlib.sha256()
    for rel, data in items:
        h.update(rel.encode("utf-8") + b"\0")
        h.update(hashlib.sha256(data).digest())
    return h.hexdigest()


def hash_rendered(files: list[tuple[str, bytes, Path]]) -> str:
    return _digest((rel, data) for rel, data, _ in files)


def hash_installed(skill_dir: Path) -> str:
    return _digest((rel, path.read_bytes()) for rel, path in _iter_files(skill_dir))


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


def manifest_path(project: Path) -> Path:
    return project / SKILLS_DIR / MANIFEST_NAME


def read_manifest(project: Path) -> dict | None:
    path = manifest_path(project)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {"error": f"unreadable manifest: {path}", "skills": {}}
    if not isinstance(data, dict) or not isinstance(data.get("skills"), dict):
        return {"error": f"malformed manifest: {path}", "skills": {}}
    return data


def write_manifest(
    project: Path, version: str, skills: dict[str, str], claude: bool
) -> Path:
    path = manifest_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "dauber_version": version,
        "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "claude_links": claude,
        "skills": dict(sorted(skills.items())),
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def version_tuple(version: str) -> tuple[int, ...]:
    """``"0.1.19"`` → ``(0, 1, 19)``; non-numeric parts end the tuple."""
    parts = []
    for p in version.split("."):
        m = re.match(r"\d+", p)
        if not m:
            break
        parts.append(int(m.group()))
    return tuple(parts)


# ---------------------------------------------------------------------------
# Install plan
# ---------------------------------------------------------------------------

# Actions: add, update, unchanged, remove, forget (dropped and already gone),
# blocked-modified (local edits), blocked-unmanaged (same name, not ours),
# keep-modified (dropped upstream but edited locally).
BLOCKING = {"blocked-modified", "blocked-unmanaged", "keep-modified"}


@dataclass
class SkillAction:
    name: str
    action: str
    files: list[tuple[str, bytes, Path]] = field(default_factory=list, repr=False)
    new_hash: str = ""


@dataclass
class InstallPlan:
    project: Path
    version: str
    previous_version: str | None
    actions: list[SkillAction]

    @property
    def blocked(self) -> list[SkillAction]:
        return [a for a in self.actions if a.action in BLOCKING]

    claude_links: bool = False

    @property
    def changes(self) -> list[SkillAction]:
        return [a for a in self.actions if a.action != "unchanged"]


def plan_install(
    src_root: Path, project: Path, version: str, force: bool = False
) -> InstallPlan:
    """Compare bundled skills with what *project* has installed."""
    manifest = read_manifest(project) or {"skills": {}}
    recorded: dict[str, str] = manifest.get("skills", {})
    dst_root = project / SKILLS_DIR
    actions: list[SkillAction] = []

    bundled = skill_names(src_root)
    for name in bundled:
        files = rendered_files(src_root / name, version)
        new_hash = hash_rendered(files)
        dst = dst_root / name
        if not dst.exists():
            action = "add"
        else:
            current = hash_installed(dst)
            if name not in recorded:
                action = "update" if force else "blocked-unmanaged"
            elif current != recorded[name]:
                action = "update" if force else "blocked-modified"
            elif current == new_hash:
                action = "unchanged"
            else:
                action = "update"
        actions.append(SkillAction(name, action, files, new_hash))

    for name in sorted(set(recorded) - set(bundled)):
        dst = dst_root / name
        if not dst.exists():
            action = "forget"
        elif hash_installed(dst) == recorded[name] or force:
            action = "remove"
        else:
            action = "keep-modified"
        actions.append(SkillAction(name, action))

    return InstallPlan(
        project,
        version,
        manifest.get("dauber_version"),
        actions,
        bool(manifest.get("claude_links")),
    )


def _write_skill(dst: Path, files: list[tuple[str, bytes, Path]]) -> None:
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)
    for rel, data, src in files:
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        shutil.copymode(src, target)


def is_source_tree(src_root: Path, project: Path) -> bool:
    """True when *project*'s skills dir is the bundled source (dauber's own repo)."""
    return (project / SKILLS_DIR).resolve() == src_root.resolve()


def apply_install(plan: InstallPlan, claude: bool) -> dict[str, list[str]]:
    """Execute a non-blocked plan; returns Claude link results by outcome.

    Claude links are sticky: once a repo has them, upgrades keep linking.
    Without changes, link drift, or a version change, nothing is written.
    """
    claude = claude or plan.claude_links
    if plan.blocked:
        raise ValueError("plan has blocked skills; resolve them or pass force")
    dst_root = plan.project / SKILLS_DIR
    dst_root.mkdir(parents=True, exist_ok=True)
    recorded: dict[str, str] = {}
    removed: list[str] = []
    for a in plan.actions:
        if a.action in {"add", "update"}:
            _write_skill(dst_root / a.name, a.files)
            recorded[a.name] = a.new_hash
        elif a.action == "unchanged":
            recorded[a.name] = a.new_hash
        elif a.action == "remove":
            shutil.rmtree(dst_root / a.name)
            removed.append(a.name)
        elif a.action == "forget":
            removed.append(a.name)

    links = {"linked": [], "ok": [], "conflict": [], "unlinked": []}
    for name in removed:
        if _remove_claude_link(plan.project, name):
            links["unlinked"].append(name)
    if claude:
        for name in recorded:
            links[link_claude(plan.project, name)].append(name)
    dirty = (
        plan.changes
        or links["linked"]
        or plan.previous_version != plan.version
        or claude != plan.claude_links
    )
    if dirty:
        write_manifest(plan.project, plan.version, recorded, claude)
    return links


# ---------------------------------------------------------------------------
# Claude Code links
# ---------------------------------------------------------------------------


def claude_link_target(name: str) -> Path:
    """Relative target from ``.claude/skills/<name>`` (survives cloning)."""
    return Path("..") / ".." / SKILLS_DIR / name


def claude_link_state(project: Path, name: str) -> str:
    """``ok`` | ``missing`` | ``conflict`` (something else holds the name)."""
    link = project / CLAUDE_SKILLS_DIR / name
    if link.is_symlink():
        return (
            "ok" if Path(os.readlink(link)) == claude_link_target(name) else "conflict"
        )
    return "conflict" if link.exists() else "missing"


def link_claude(project: Path, name: str) -> str:
    """Create the per-skill link; returns ``linked``, ``ok``, or ``conflict``."""
    state = claude_link_state(project, name)
    if state != "missing":
        return state
    link = project / CLAUDE_SKILLS_DIR / name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(claude_link_target(name), target_is_directory=True)
    return "linked"


def _remove_claude_link(project: Path, name: str) -> bool:
    if claude_link_state(project, name) == "ok":
        (project / CLAUDE_SKILLS_DIR / name).unlink()
        return True
    return False


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------


def legacy_copies(project: Path | None, names: set[str], home: Path) -> list[str]:
    """Dauber skills outside the repo-local install that may shadow or confuse it."""
    found = []
    places = [home / ".pi" / "agent" / "skills", home / ".claude" / "skills"]
    if project is not None:
        places.insert(0, project / LEGACY_PI_DIR)
    for base in places:
        for name in sorted(names):
            p = base / name
            if (p / "SKILL.md").is_file():
                found.append(str(p))
    return found


def skill_status(src_root: Path, project: Path, version: str) -> dict:
    """Read-only report of the repo-local install against this dauber."""
    manifest = read_manifest(project)
    recorded: dict[str, str] = (manifest or {}).get("skills", {})
    bundled = skill_names(src_root)
    dst_root = project / SKILLS_DIR
    skills = {}
    for name in sorted(set(bundled) | set(recorded)):
        dst = dst_root / name
        if not dst.exists():
            state = "not-installed" if name in bundled else "gone"
        else:
            current = hash_installed(dst)
            if name not in recorded:
                state = "unmanaged"
            elif current != recorded[name]:
                state = "modified"
            elif name not in bundled:
                state = "dropped"
            elif current != hash_rendered(rendered_files(src_root / name, version)):
                state = "outdated"
            else:
                state = "current"
        entry = {"state": state}
        if (project / CLAUDE_SKILLS_DIR).is_dir() or (manifest or {}).get(
            "claude_links"
        ):
            entry["claude"] = claude_link_state(project, name)
        skills[name] = entry
    installed = (manifest or {}).get("dauber_version")
    return {
        "project": str(project),
        "dauber_version": version,
        "installed_version": installed,
        "manifest_error": (manifest or {}).get("error"),
        "skills": skills,
    }


# ---------------------------------------------------------------------------
# Stale check (runs on every command; must stay cheap and never raise)
# ---------------------------------------------------------------------------

SKIP_CHECK_ENV = "DAUBER_NO_SKILL_CHECK"


def _check_disabled(project: Path) -> bool:
    if os.environ.get(SKIP_CHECK_ENV, "").strip().lower() not in {
        "",
        "0",
        "false",
        "no",
    }:
        return True
    from dauber.core.config_files import read_global_config, read_local_config

    for read in (read_global_config, lambda: read_local_config(project)):
        try:
            if read().get("skill_check") is False:
                return True
        except Exception:  # unreadable config is reported elsewhere
            continue
    return False


def stale_warnings(start: Path, version: str) -> list[str]:
    """One-line warnings about repo-local skills; no hashing, no Canvas.

    Silent when the repo has no manifest and no legacy ``.pi/skills/`` copies.
    """
    project = find_project_root(start)
    if project is None or _check_disabled(project):
        return []
    out: list[str] = []
    manifest = read_manifest(project)
    if manifest is not None:
        installed = manifest.get("dauber_version")
        if manifest.get("error"):
            # Without recorded hashes a plain install blocks every skill.
            out.append(
                f"dauber: skills manifest is unreadable ({manifest_path(project)}); "
                "restore it, or run `dauber skills install --force` to reinstall "
                "(overwrites local edits to dauber skills)"
            )
        elif not isinstance(installed, str):
            out.append(
                f"dauber: skills manifest has no version ({manifest_path(project)}); "
                "run `dauber skills install`"
            )
        elif version_tuple(installed) < version_tuple(version):
            out.append(
                f"dauber: repo skills are from dauber {installed}, this is {version}; "
                "run `dauber skills install` to update them"
            )
        elif version_tuple(installed) > version_tuple(version):
            out.append(
                f"dauber: repo skills are from dauber {installed}, newer than this "
                f"dauber {version}; upgrade dauber"
            )
    legacy_root = project / LEGACY_PI_DIR
    if legacy_root.is_dir():
        names = set(skill_names(bundled_skills_root())) | set(RETIRED_SKILLS)
        legacy = [n for n in skill_names(legacy_root) if n in names]
        if legacy:
            out.append(
                f"dauber: old dauber skills in {LEGACY_PI_DIR}/ shadow .agents/skills/ "
                f"in Pi ({', '.join(legacy)}); remove them and run `dauber skills install`"
            )
    return out
