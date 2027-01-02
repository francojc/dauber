"""Every ``dauber`` command written in a skill or the README must parse.

Commands are checked against the real Typer command tree; nothing is executed.

- Shell code blocks in skills are parsed strictly: options, required arguments,
  and argument count. ``{placeholders}`` stand in for values.
- Inline code, display templates, and the README may use usage notation
  (``[--flag]``, ``a|b``), so only the command path and option names are checked.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterator
from pathlib import Path

import click
import pytest
from typer.main import get_command

from dauber.cli.app import app

REPO = Path(__file__).resolve().parents[2]
SKILL_DOCS = sorted((REPO / ".agents" / "skills").rglob("*.md"))
ROOT = get_command(app)
assert isinstance(ROOT, click.Group)

_FENCE = re.compile(r"^[ \t]*```(\w*)[^\n]*\n(.*?)^[ \t]*```", re.DOTALL | re.MULTILINE)
_INLINE = re.compile(r"`([^`\n]+)`")
_COMMAND = re.compile(r"(?:^|(?<=[\s(]))dauber[ \t]+(\S.*)")
_SHELL = {"bash", "sh", "shell", "zsh", "console"}
_PLACEHOLDER = re.compile(r"[{}<>…]|\.\.\.")
_OPTION = re.compile(r"(?<![\w-])--?[a-zA-Z][\w-]*\*?")
_STOP = {"|", "||", "&&", ";", ">", ">>", "<", "&"}


def _options(cmd: click.Command) -> set[str]:
    names = {"--help"}
    for p in cmd.params:
        if isinstance(p, click.Option):
            names.update(p.opts, p.secondary_opts)
    return names


def _takes_value(cmd: click.Command, name: str) -> bool:
    return any(
        isinstance(p, click.Option) and name in p.opts and not p.is_flag
        for p in cmd.params
    )


def _walk(tokens: list[str]) -> tuple[list[click.Command], list[str], str | None]:
    """Follow *tokens* down the tree: ``(commands reached, rest, error)``."""
    tokens = list(tokens)
    while tokens and tokens[0].startswith("-"):
        opt = tokens.pop(0)
        if opt not in _options(ROOT):
            return [], tokens, f"no global option {opt}"
        if _takes_value(ROOT, opt) and tokens:
            tokens.pop(0)
    current: list[click.Command] = [ROOT]
    while tokens and isinstance(current[0], click.Group):
        if tokens[0].startswith("-") or _PLACEHOLDER.search(tokens[0]):
            break
        found = []
        for name in tokens[0].split("|"):
            sub = current[0].commands.get(name)
            if sub is None:
                return [], tokens, f"no command {name!r}"
            found.append(sub)
        tokens.pop(0)
        current = found
    return current, tokens, None


def check_loose(text: str) -> str | None:
    """Check command path and option names only."""
    text = re.split(r"\s(?:&&|>|#)\s", text.replace("\\|", "|"))[0]
    text = re.sub(r"'[^']*'|\"[^\"]*\"", "VALUE", text)
    cmds, rest, error = _walk(text.split())
    if error:
        return error
    if not rest:
        return None
    allowed = set().union(*(_options(c) for c in cmds))
    for opt in _OPTION.findall(" ".join(rest)):
        prefix = opt.rstrip("*")
        if opt not in allowed and not (
            opt.endswith("*") and any(a.startswith(prefix) for a in allowed)
        ):
            return f"no option {opt} for this command"
    return None


def check_strict(text: str) -> str | None:
    """Parse as the CLI would, without running the command."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    tokens: list[str] = []
    for tok in lexer:
        if tok in _STOP:
            break
        tokens.append(tok)
    if any("[" in t for t in tokens):
        return check_loose(text)
    cmds, rest, error = _walk(tokens)
    if error:
        return error
    cmd = cmds[0]
    if isinstance(cmd, click.Group):
        if cmd is ROOT and not rest:
            return None  # only global flags, e.g. `dauber --test`
        if any(_PLACEHOLDER.search(t) for t in rest):
            return None
        return "incomplete command"
    if "--help" in rest or "..." in rest or "…" in rest:
        return check_loose(text)
    try:
        cmd.make_context(cmd.name, rest)
    except click.MissingParameter as exc:
        return exc.format_message()
    except click.BadParameter as exc:
        # A placeholder cannot satisfy a typed value (e.g. `--points {pts}`).
        return None if _PLACEHOLDER.search(" ".join(rest)) else exc.format_message()
    except click.UsageError as exc:
        return exc.format_message()
    return None


def commands_in(
    markdown: str, *, usage: bool = False, shorthand: bool = False
) -> Iterator[tuple[str, bool]]:
    """Yield ``(command text after "dauber", strict)``.

    *usage* marks documents whose code blocks use usage notation; *shorthand*
    marks the command map, which writes ``pages list`` for ``dauber pages list``.
    """
    markdown = markdown.replace("\r\n", "\n")
    for m in _FENCE.finditer(markdown):
        shell = m.group(1).lower() in _SHELL
        for line in re.sub(r"\\\n\s*", " ", m.group(2)).splitlines():
            hit = _COMMAND.search(line)
            if not hit or line.lstrip().startswith("#"):
                continue
            first = hit.group(1).split()[0]
            if shell or first.startswith("--") or first in ROOT.commands:
                strict = shell and not usage
                text = hit.group(1)
                yield (text if strict else text.rstrip(").,")), strict
    for m in _INLINE.finditer(_FENCE.sub("", markdown)):
        text = m.group(1).strip()
        hit = re.match(r"(?:uv run )?dauber\s+(.*)", text)
        if hit:
            yield hit.group(1), False
        elif shorthand and text and text.split()[0] in ROOT.commands:
            yield text, False


def problems(path: Path, *, usage: bool = False) -> list[str]:
    out = []
    markdown = path.read_text(encoding="utf-8")
    shorthand = path.name == "commands.md"
    for text, strict in commands_in(markdown, usage=usage, shorthand=shorthand):
        error = (check_strict if strict else check_loose)(text)
        if error:
            out.append(f"dauber {text}\n      -> {error}")
    return out


@pytest.mark.parametrize(
    "path", SKILL_DOCS, ids=lambda p: p.relative_to(REPO / ".agents/skills").as_posix()
)
def test_skill_commands_parse(path: Path):
    found = problems(path)
    assert not found, "\n  " + "\n  ".join(found)


def test_readme_commands_parse():
    found = problems(REPO / "README.md", usage=True)
    assert not found, "\n  " + "\n  ".join(found)


@pytest.mark.parametrize(
    "path", SKILL_DOCS, ids=lambda p: p.relative_to(REPO / ".agents/skills").as_posix()
)
def test_skills_are_harness_neutral(path: Path):
    """No slash commands or `uv run` (course repos have dauber on PATH)."""
    text = path.read_text(encoding="utf-8")
    assert "uv run dauber" not in text
    assert not re.findall(
        r"/(?:assess|assignments|content|course|discuss|grading|rubrics):[\w-]+", text
    )


# -- the checker itself --


@pytest.mark.parametrize(
    "text",
    [
        "courses show 1",  # positional course, removed in v0.1.4
        "courses show --format json",  # global option after the subcommand
        "assess submit FILE",  # missing argument
        "assess submit FILE 1 2",  # extra argument
        "nope list",
        "pages nope",
        "pages",
        "--bogus pages list",
    ],
)
def test_checker_rejects(text: str):
    assert check_strict(text)


@pytest.mark.parametrize(
    "text",
    [
        "--format json courses show --course {id} > /tmp/x.json",
        "--format json assess submit {file} {assignment_id} --confirm",
        "--test",
        "pages list | head",
    ],
)
def test_checker_accepts(text: str):
    assert check_strict(text) is None


def test_checker_finds_commands():
    md = (
        "Run `dauber pages list` now.\n\n"
        "- item:\n\n"
        "  ```bash\n  uv run dauber assess setup 1 \\\n    --anonymize\n  ```\n"
    )
    assert list(commands_in(md)) == [
        ("assess setup 1  --anonymize", True),
        ("pages list", False),
    ]
