"""Fixtures for skill helper-script tests.

Scripts run as subprocesses with a stub ``dauber`` (and ``pandoc``) first on
PATH. The dauber stub records each invocation to ``calls.jsonl`` and answers
from ``responses.json`` keyed by "<group> <command>". No Canvas access.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / ".agents" / "skills"

_DAUBER_STUB = r"""#!{python}
import json, os, sys
from pathlib import Path

state = Path(os.environ["DAUBER_STUB_DIR"])
args = sys.argv[1:]
record = {"argv": args}
for flag in ("--message-file", "--body-file", "--description-file"):
    if flag in args:
        path = args[args.index(flag) + 1]
        key = flag.lstrip("-").replace("-", "_") + "_content"
        record[key] = Path(path).read_text(encoding="utf-8")
with (state / "calls.jsonl").open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(record, ensure_ascii=False) + "\n")

rest = args[2:] if args[:1] == ["--format"] else args
responses = json.loads((state / "responses.json").read_text(encoding="utf-8"))
# Most specific match wins: full argv (minus --format json), then "<group> <cmd>".
key = " ".join(rest)
if key not in responses:
    key = " ".join(rest[:2])
if key not in responses:
    print(f"stub: no response for {key!r}", file=sys.stderr)
    sys.exit(1)
resp = responses[key]
if "stderr" in resp:
    print(resp["stderr"], file=sys.stderr)
print(json.dumps(resp.get("json", {})))
sys.exit(resp.get("exit", 0))
"""

# Minimal Markdown → HTML: paragraphs only. Enough to prove the pipeline.
_PANDOC_STUB = r"""#!{python}
import sys
text = sys.stdin.read().strip()
paras = [p.strip() for p in text.split("\n\n") if p.strip()]
print("".join(f"<p>{p}</p>\n" for p in paras), end="")
"""


@dataclass
class StubEnv:
    root: Path
    env: dict[str, str]

    def respond(
        self, key: str, data: object, *, exit: int = 0, stderr: str = ""
    ) -> None:
        path = self.root / "responses.json"
        responses = json.loads(path.read_text(encoding="utf-8"))
        responses[key] = {
            "json": data,
            "exit": exit,
            **({"stderr": stderr} if stderr else {}),
        }
        path.write_text(json.dumps(responses), encoding="utf-8")

    def calls(self) -> list[dict]:
        path = self.root / "calls.jsonl"
        if not path.is_file():
            return []
        return [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]


@pytest.fixture()
def stub_env(tmp_path: Path) -> StubEnv:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for name, body in (("dauber", _DAUBER_STUB), ("pandoc", _PANDOC_STUB)):
        exe = bindir / name
        exe.write_text(body.replace("{python}", sys.executable), encoding="utf-8")
        exe.chmod(0o755)
    state = tmp_path / "state"
    state.mkdir()
    (state / "responses.json").write_text("{}", encoding="utf-8")
    xdg = tmp_path / "xdg"
    (xdg / "dauber").mkdir(parents=True)
    env = {
        "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
        "DAUBER_STUB_DIR": str(state),
        "XDG_CONFIG_HOME": str(xdg),
        "HOME": str(tmp_path / "home"),
        "PYTHONIOENCODING": "utf-8",
    }
    return StubEnv(root=state, env=env)


@pytest.fixture()
def run_skill_script(stub_env: StubEnv) -> Callable[..., subprocess.CompletedProcess]:
    def _run(
        skill: str, script: str, *args: str, cwd: Path
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", str(SKILLS / skill / "scripts" / script), *args],
            cwd=cwd,
            env=stub_env.env,
            capture_output=True,
            text=True,
            check=False,
        )

    return _run
