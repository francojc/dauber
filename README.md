# dauber

[![CI](https://github.com/francojc/dauber/actions/workflows/ci.yml/badge.svg)](https://github.com/francojc/dauber/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/dauber)](https://pypi.org/project/dauber/)
[![Python versions](https://img.shields.io/pypi/pyversions/dauber)](https://pypi.org/project/dauber/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Canvas LMS from your terminal. `dauber` lets instructors list courses, create assignments, manage pages and modules, inspect submissions, post grades, work with rubrics, and run AI-assisted grading workflows without clicking through Canvas.

You do not need to be a programmer to use it. You need a terminal, Python, and a Canvas API token.

## Contents

- [Installation](#installation)
- [First-time setup](#first-time-setup)
- [Quick start](#quick-start)
- [Global flags](#global-flags)
- [Commands](#commands)
  - [courses](#dauber-courses)
  - [assignments](#dauber-assignments)
  - [rubrics](#dauber-rubrics)
  - [grading](#dauber-grading)
  - [assess](#dauber-assess)
  - [modules](#dauber-modules)
  - [pages](#dauber-pages)
  - [discussions](#dauber-discussions)
  - [quizzes](#dauber-quizzes)
  - [config](#dauber-config)
  - [skills](#dauber-skills)
- [Configuration](#configuration)
- [Output formats](#output-formats)
- [Anonymizing student data](#anonymizing-student-data)
- [Agent skills](#agent-skills)
- [Shell completions](#shell-completions)
- [Development](#development)

---

## Installation

### PyPI with uv, recommended

[`uv`](https://docs.astral.sh/uv/) is a fast Python package installer. If you already have `uv`, install `dauber` as a command-line tool:

```bash
uv tool install dauber
dauber --version
```

If your shell cannot find `dauber`, run:

```bash
uv tool update-shell
```

Then restart your terminal.

### Run once with uvx

Use `uvx` when you want to try `dauber` without installing it permanently:

```bash
uvx dauber --version
uvx dauber --help
```

You can run any command this way:

```bash
uvx dauber courses list
```

For regular use, `uv tool install dauber` is nicer because you can type `dauber` directly.

### PyPI with pip

If you prefer standard Python tooling:

```bash
pip install dauber
dauber --version
```

Depending on your Python setup, you may need:

```bash
python -m pip install dauber
dauber --version
```

If `dauber` is installed but not found, your Python scripts directory is probably not on your `PATH`.

### From source

Use this if you want latest code from GitHub or plan to edit `dauber` itself:

```bash
git clone https://github.com/francojc/dauber.git
cd dauber
uv tool install .
dauber --version
```

For editable development install, where local code changes take effect immediately:

```bash
uv tool install -e .
```

### Requirements

- Python 3.11 or newer
- Canvas account with permission to use Canvas API
- Canvas API token
- Canvas base URL, usually something like `https://your-institution.instructure.com`

---

## First-time setup

### 1. Get Canvas API token

In Canvas, open:

```text
Account > Settings > Approved Integrations > New Access Token
```

Create a token, copy it, and keep it private. Treat it like a password.

### 2. Provide credentials

Either set environment variables:

```bash
export CANVAS_API_KEY="your-canvas-api-token"
export CANVAS_BASE_URL="https://your-institution.instructure.com"
```

Or keep the token in a password manager and tell `dauber` how to fetch it, in the global config (`~/.config/dauber/config.toml`):

```toml
canvas_base_url = "https://your-institution.instructure.com"
canvas_api_key_command = "pass show API/CANVAS_API_KEY"
```

`dauber` runs the command only when a Canvas call needs the key and uses the first line it prints. Environment variables take precedence. There is no default Canvas host: without a base URL, `dauber` stops with an error.

Do not include `/api/v1`; `dauber` adds that automatically.

### 3. Test connection

```bash
dauber --test
```

If connection works, try:

```bash
dauber courses list
```

### 4. Optional course config

Inside a course project folder, run:

```bash
dauber config init
```

This creates `./dauber/config.toml`, so you do not need to pass `--course` on every command.

---

## Quick start

```bash
# Show help
dauber --help

# List your Canvas courses
dauber courses list

# Show one course, using course code or Canvas numeric ID
dauber courses show --course IS505

# List assignments in a course
dauber assignments list --course IS505

# Show assignment details
dauber assignments show --course IS505 42

# View submissions
dauber grading submissions --course IS505 42

# View submissions without student names/emails
dauber grading submissions --course IS505 42 --anonymize

# Save machine-readable JSON
dauber --format json grading submissions --course IS505 42 > submissions.json
```

`IS505` is example course code. `42` is example Canvas assignment ID.

---

## Global flags

These flags work from top-level `dauber` command.

| Flag | Short | Description |
|---|---|---|
| `--help` | | Show help |
| `--version` | `-V` | Print installed version |
| `--format <mode>` | `-f` | Output format: `table`, `json`, `plain`, or `csv` |
| `--test` | | Test Canvas API connection |
| `--config` | | Show current API URL and masked token |
| `--install-completion` | | Install shell tab-completion |
| `--show-completion` | | Print completion script |

---

## Commands

### `dauber courses`

List courses, inspect one course, and view enrollments.

```text
dauber courses list [--concluded]
dauber courses show [--course COURSE]
dauber courses enrollments [--course COURSE]
```

Examples:

```bash
dauber courses list
dauber courses list --concluded
dauber courses show --course IS505
dauber courses enrollments --course IS505
```

`--course` accepts course code, such as `IS505`, or numeric Canvas course ID.

---

### `dauber assignments`

Create, update, list, and inspect assignments.

```text
dauber assignments list [--course COURSE]
dauber assignments groups [--course COURSE]
dauber assignments show [--course COURSE] ASSIGNMENT_ID
dauber assignments create [--course COURSE] NAME [--points N] [--unlock-at ISO] [--due ISO]
                          [--lock-at ISO] [--types a,b] [--group ID]
                          [--description HTML | --description-file FILE] [--publish]
dauber assignments update [--course COURSE] ASSIGNMENT_ID [--name NAME] [--points N]
                          [--unlock-at ISO] [--due ISO] [--lock-at ISO] [--clear-*]
                          [--types a,b] [--group ID]
                          [--description HTML | --description-file FILE]
                          [--publish/--unpublish]
```

`--group` takes an ID from `assignments groups` and is validated first, because Canvas silently ignores unknown group IDs. `assignments show` returns the stripped `description` plus the raw `description_html`.

Examples:

```bash
dauber assignments list --course IS505
dauber assignments show --course IS505 42
dauber assignments create --course IS505 "Reflection 1" --points 10 --publish
dauber assignments update --course IS505 42 --points 15
```

List table output includes `assignment_group_name` beside assignment name. `assignments list` and `assignments show` JSON output also include `assignment_group_id`, `assignment_group_name`, and `assignment_group_weight`.

For guided assignment creation from Markdown files, use the `canvas-assignments` Pi skill (or `/assignments:create` in Claude Code).

---

### `dauber rubrics`

List, inspect, create, import, and attach rubrics.

```text
dauber rubrics list [--course COURSE]
dauber rubrics show [--course COURSE] RUBRIC_ID
dauber rubrics create [--course COURSE] --file PATH
dauber rubrics import [--course COURSE] --csv PATH
dauber rubrics attach [--course COURSE] RUBRIC_ID ASSIGNMENT_ID [--use-for-grading]
```

Examples:

```bash
dauber rubrics list --course IS505
dauber rubrics show --course IS505 123
dauber rubrics create --course IS505 --file rubric.json
dauber rubrics import --course IS505 --csv rubric.csv
dauber rubrics attach --course IS505 123 42 --use-for-grading
```

Minimal rubric JSON:

```json
{
  "title": "Essay Rubric",
  "criteria": [
    {
      "description": "Thesis",
      "points": 25,
      "ratings": [
        {"description": "Excellent", "points": 25},
        {"description": "Needs work", "points": 10},
        {"description": "Missing", "points": 0}
      ]
    }
  ]
}
```

---

### `dauber grading`

View submissions, inspect individual student work, and post grades.

```text
dauber grading submissions [--course COURSE] ASSIGNMENT_ID [--anonymize]
dauber grading show [--course COURSE] ASSIGNMENT_ID USER_ID [--anonymize]
dauber grading submit [--course COURSE] ASSIGNMENT_ID USER_ID GRADE [--comment TEXT]
dauber grading submit-rubric [--course COURSE] ASSIGNMENT_ID USER_ID FILE [--comment TEXT]
```

Examples:

```bash
dauber grading submissions --course IS505 42
dauber grading submissions --course IS505 42 --anonymize
dauber grading show --course IS505 42 1001
dauber grading submit --course IS505 42 1001 9.5 --comment "Nice work."
dauber grading submit-rubric --course IS505 42 1001 assessment.json
```

---

### `dauber assess`

Rubric-based assessment workflow. Useful for staged grading and AI-assisted grading.

```text
dauber assess setup [--course COURSE] ASSIGNMENT_ID [--exclude-graded] [--anonymize]
dauber assess load FILE
dauber assess update FILE USER_ID [--rubric-json JSON] [--approved]
dauber assess submit FILE [--course COURSE] ASSIGNMENT_ID [--confirm] [--overwrite-graded]
```

Typical flow:

```bash
dauber assess setup --course IS505 42 --anonymize         # prints FILE
dauber assess load FILE
dauber assess submit FILE --course IS505 42               # dry run
dauber assess submit FILE --course IS505 42 --confirm
```

`submit` runs dry-run by default: it reads current Canvas grades and lists who would be graded. It only posts grades when `--confirm` is present. Students who already have a grade or rubric assessment in Canvas are skipped unless you add `--overwrite-graded`, and a file built for another course or assignment is refused.

Without `--output`, `setup` writes to `dauber/assessments/` and adds a `.gitignore` there, since the files contain student work. If you choose another path, keep it out of git yourself.

---

### `dauber modules`

Manage Canvas modules and module items.

```text
dauber modules list [--course COURSE] [--items] [--search TEXT]
dauber modules show [--course COURSE] MODULE_ID
dauber modules create [--course COURSE] NAME [--position N] [--publish]
dauber modules update [--course COURSE] MODULE_ID [--name NAME] [--publish/--unpublish]
dauber modules delete [--course COURSE] MODULE_ID

dauber modules items list [--course COURSE] MODULE_ID
dauber modules items show [--course COURSE] MODULE_ID ITEM_ID
dauber modules items create [--course COURSE] MODULE_ID TITLE --type TYPE [--content-id ID] [--page-url SLUG] [--url URL]
dauber modules items update [--course COURSE] MODULE_ID ITEM_ID [--title TITLE] [--position N]
dauber modules items delete [--course COURSE] MODULE_ID ITEM_ID
```

Module item types:

| Type | Needed option |
|---|---|
| `Page` | `--page-url` |
| `Assignment` | `--content-id` |
| `Discussion` | `--content-id` |
| `File` | `--content-id` |
| `ExternalUrl` | `--url` |
| `SubHeader` | none |

For an `ExternalUrl` item, retain familiar `--url`; dauber sends Canvas API field `external_url`.

Example:

```bash
dauber modules items create --course IS505 2 "Plan del día" --type ExternalUrl --url https://example.org/plan.html
```

---

### `dauber pages`

Create, update, list, inspect, and delete Canvas pages.

```text
dauber pages list [--course COURSE] [--search TEXT] [--sort title|created_at|updated_at]
dauber pages show [--course COURSE] PAGE_URL
dauber pages create [--course COURSE] TITLE [--body TEXT | --body-file FILE] [--publish]
dauber pages update [--course COURSE] PAGE_URL [--title TITLE] [--body TEXT | --body-file FILE]
dauber pages delete [--course COURSE] PAGE_URL
```

Example:

```bash
dauber pages create --course IS505 "Week 1 Overview" --body "Welcome to week 1." --publish
```

Canvas pages use URL slugs, such as `week-1-overview`.

---

### `dauber discussions`

Manage Canvas discussions and announcements.

```text
dauber discussions list [--course COURSE] [--announcements]
dauber discussions show [--course COURSE] TOPIC_ID
dauber discussions create [--course COURSE] TITLE [--message TEXT | --message-file FILE]
                          [--announcement] [--publish] [--pinned]
                          [--delayed-post-at ISO] [--lock-at ISO]
dauber discussions update [--course COURSE] TOPIC_ID [--title TITLE]
                          [--message TEXT | --message-file FILE]
                          [--publish/--unpublish] [--pin/--unpin]
                          [--delayed-post-at ISO | --clear-delayed-post-at]
                          [--lock-at ISO | --clear-lock-at]
```

`--message-file` reads an HTML body from a UTF-8 file, which avoids shell quoting for long bodies. `--delayed-post-at` hides a topic until that time; Canvas posts it then. Announcements cannot be drafts, so use `--delayed-post-at` to stage one without notifying students. Date edits on `update` keep the topic's current published state. `discussions show` returns the stripped `message` plus the raw `message_html`.

Examples:

```bash
dauber discussions list --course IS505
dauber discussions list --course IS505 --announcements
dauber discussions create --course IS505 "Reminder" --message "Project due Friday." --announcement --publish
dauber discussions create --course IS505 "Week 3" --message-file week3.html \
  --announcement --publish --delayed-post-at 2026-12-09T08:00:00-05:00
```

---

### `dauber quizzes`

Discover Canvas Classic Quizzes and export their reports, including the
Student Analysis CSV. New Quizzes (Quizzes.Next) are not supported.

```text
dauber quizzes list [--course COURSE] [--search TEXT]
dauber quizzes show [--course COURSE] QUIZ_ID
dauber quizzes resolve-assignment [--course COURSE] ASSIGNMENT_ID
dauber quizzes reports list [--course COURSE] QUIZ_ID
dauber quizzes reports create [--course COURSE] QUIZ_ID [--type TYPE] [--all-versions]
dauber quizzes reports show [--course COURSE] QUIZ_ID REPORT_ID
dauber quizzes reports download [QUIZ_ID] [--assignment ID] [--type TYPE]
    [--all-versions] [--output PATH] [--wait|--no-wait] [--force] [--regenerate]
    [--timeout SECONDS]
```

Examples:

```bash
# resolve an assignment to its Classic Quiz
dauber quizzes resolve-assignment 614873 --course 74806

# download the Student Analysis CSV for several autoevaluaciones
for assignment in 614873 616448 618813; do
  dauber quizzes reports download --assignment "$assignment" \
    --course 74806 --output _data/autoevaluaciones/F25/
done
```

Notes:

- Assignment IDs and quiz IDs are different Canvas identifiers.
  `resolve-assignment` (or `--assignment`) bridges them.
- `--output` accepts a directory (filename derived from the quiz title) or an
  exact `.csv` path. Existing files are never overwritten without `--force`.
- `--regenerate` requests a fresh report; without it, a completed report is
  reused when Canvas still has its attachment.
- Progress is written to stderr, so `--format json` and `--format csv` stay
  machine-readable.

---

### `dauber config`

Manage global and course-local config files.

```text
dauber config init [--base PATH]
dauber config global [--defaults]
dauber config show
```

Examples:

```bash
dauber config global              # interactive global setup
dauber config global --defaults   # write starter global config
dauber config init                # create local ./dauber/config.toml; asks for missing
                                  # canvas_base_url / canvas_api_key_command (saved globally)
dauber config show                # show merged config and sources
```

---

### `dauber skills`

Install dauber's agent skills into a course repo, and check whether they match this version of dauber.

```text
dauber skills install [--claude] [--force] [--dry-run] [--dir PATH]
dauber skills status
```

| Invocation | Effect |
|---|---|
| `dauber skills install` | Copy the skills to `<repo>/.agents/skills/` (read by Pi and Codex) |
| `dauber skills install --claude` | Also link each skill into `<repo>/.claude/skills/` for Claude Code |
| `dauber skills install --dry-run` | Show what would change; write nothing |
| `dauber skills install --force` | Overwrite skills you edited, or same-named skills dauber did not install |
| `dauber skills status` | Compare installed skills with this dauber; list old copies elsewhere |

`<repo>` is the nearest folder with `dauber/config.toml`, else the git root. dauber never writes skills into your home folder. See [Agent skills](#agent-skills).

---

## Configuration

`dauber` reads Canvas credentials from environment variables or the global config, and course defaults from TOML files.

### Credentials

| Source | Key | Description |
|---|---|---|
| env | `CANVAS_API_KEY` | Canvas API token (highest precedence) |
| env | `CANVAS_API_KEY_COMMAND` | Command that prints the token |
| global config | `canvas_api_key_command` | Command that prints the token, e.g. `pass show API/CANVAS_API_KEY` |
| env | `CANVAS_BASE_URL` | Institution Canvas URL, without `/api/v1` |
| global config | `canvas_base_url` | Same, used when the env var is unset |

Both config keys are read only from the global config; in a local `dauber/config.toml` they are ignored with a warning, so a cloned course repo cannot run commands or redirect your token. The command runs without a shell, with a 30-second timeout; its output is never printed or stored.

Example:

```bash
export CANVAS_API_KEY="your-canvas-api-token"
export CANVAS_BASE_URL="https://your-institution.instructure.com"
```

### Config files

Local config overrides global config.

| Scope | Path | Purpose |
|---|---|---|
| Global | `~/.config/dauber/config.toml` | Instructor-wide defaults |
| Local | `./dauber/config.toml` | Course/project-specific defaults |

Create them with:

```bash
dauber config global
dauber config init
```

Show active settings:

```bash
dauber config show
```

---

## Output formats

Most commands support `--format` / `-f`.

| Format | Best for |
|---|---|
| `table` | Reading in terminal, default |
| `json` | Saving, piping to tools, AI workflows |
| `plain` | Simple text output |
| `csv` | Spreadsheets and data tools |

Examples:

```bash
dauber --format table courses list
dauber --format json assignments list --course IS505
dauber --format csv grading submissions --course IS505 42 > submissions.csv
```

---

## Anonymizing student data

Use `--anonymize` when output may be shared with an AI tool or saved outside Canvas.

```bash
dauber --format json assess setup --course IS505 42 --anonymize
dauber grading submissions --course IS505 42 --anonymize
dauber grading show --course IS505 42 1001 --anonymize
```

With `--anonymize`, `user_name` and `user_email` are removed. `user_id` remains because Canvas needs it to submit grades back to correct student.

Affected commands:

- `assess setup`
- `grading submissions`
- `grading show`

---

## Agent skills

Some workflows need several `dauber` commands plus judgment, drafting, or review. dauber ships them as [Agent Skills](https://agentskills.io): folders with a `SKILL.md` plus helper scripts. One copy works in every harness that reads the standard location.

Install them into a course repo:

```bash
cd ~/courses/spa282
dauber skills install            # → .agents/skills/  (Pi, Codex)
dauber skills install --claude   # also → .claude/skills/ links (Claude Code)
```

| Harness | Reads |
|---|---|
| Pi | `.agents/skills/` |
| Codex | `.agents/skills/` |
| Claude Code | `.claude/skills/` – `--claude` adds one relative symlink per skill to `.agents/skills/` |

**Upgrades.** After upgrading dauber, run `dauber skills install` again. It replaces skills you have not changed, removes skills a release dropped, leaves your own skills alone, and stops if you edited one of dauber's skills (use `--force` to overwrite). Once a repo has Claude links, upgrades keep them.

**Stale skills.** `.agents/skills/.dauber-skills.json` records the dauber version that installed the skills. When it differs from the dauber you run, every command prints a one-line notice on stderr (never stdout, so `--format json` stays clean). Turn it off with `DAUBER_NO_SKILL_CHECK=1` or `skill_check = false` in config.

**Commit or not – your call.** Commit `.agents/skills/` (and `.claude/skills/`) so clones work immediately, or add them to `.gitignore` and run `dauber skills install` in each clone.

**Moving from 0.1.18 or earlier.** Remove old dauber skills from `~/.pi/agent/skills/`, `./.pi/skills/`, and `~/.claude/commands/`; `dauber skills status` lists the skill folders it finds (not the Claude command files). `dauber commands install --pi` still works for one release as an alias.

The workflow skills:

| Skill | What it does |
|---|---|
| `dauber` | Core conventions loaded before any Canvas task: config preflight (`scripts/context.py`), credentials, read vs. write commands, Markdown → HTML, FERPA, preview → approval → confirm write protocol |
| `canvas-announcements` | Dated Markdown (`_anuncios/YYYY-MM-DD-name.md`) → Pandoc HTML → preview → approved publish (immediate or scheduled with `--post-at`), with duplicate checks and an audit log (`dauber/logs/announcements.jsonl`) |
| `canvas-pages` | Markdown/HTML file → Canvas page, created once and then updated in place (`dauber/logs/pages.jsonl`, keyed by `page_id`), text-diff preview, unpublished by default, optional module placement |
| `canvas-assignments` | Markdown instructions + TOML front matter (points, group, dates, types, rubric) → assignment created once, then updated in place; field-by-field change preview; rubric attached for grading |
| `canvas-gradebook-sync` | External gradebook CSV → email join → per-assignment dry run with a plan id → apply only the approved plan; drift, grade-decrease, and unpublished-assignment guards; audit log with Canvas user IDs only |
| `canvas-course-setup` | Pick the Canvas course, write `dauber/config.toml` non-interactively, add `.gitignore` entries for student data, and report `_variables.yaml` links that still point to an old course copy |

**Audit logs.** Workflow skills append JSONL records to `dauber/logs/` in your course repo: `announcements.jsonl`, `pages.jsonl`, `assignments.jsonl`, and `setup.jsonl` (commit these), plus `gradebook/sync-<time>.jsonl` (grades per Canvas user ID; keep out of git – `canvas-course-setup` adds it to `.gitignore`). Records are keyed by the source file's path relative to the repo root. Logs that 0.1.17 wrote next to source files are imported automatically on the next write.

Older skills (`assess-*`, `course-overview`, `grading-overview`, `rubrics-create`) still ship and are being replaced in v0.2.0.

---

## Shell completions

Install tab-completion for your current shell:

```bash
dauber --install-completion
```

Then restart your terminal.

To inspect completion script instead:

```bash
dauber --show-completion
```

---

## Development

```bash
uv sync                         # install dependencies
uv run dauber --help             # run from source
uv run pytest tests/             # run tests
uv run ruff check src/ tests/    # lint
uv run ruff format src/ tests/   # format
```

With coverage:

```bash
uv run python -m pytest --cov=dauber --cov-report=term-missing tests/
```

Integration tests require live Canvas sandbox credentials. Read-only checks run as-is; tests that create and delete temporary content (module items, assignment availability windows) need `CANVAS_SANDBOX_WRITE_ENABLED=1`. Use a dedicated sandbox course:

```bash
CANVAS_SANDBOX_COURSE_ID=123 \
CANVAS_API_KEY=... \
CANVAS_BASE_URL=https://your-institution.instructure.com \
uv run python -m pytest tests/integration/ -m integration
```

Write-enabled tests (`test_module_items.py`, `test_module_external_url.py`, `test_assignment_availability.py`) create and delete temporary content. Enable them explicitly:

```bash
CANVAS_SANDBOX_COURSE_ID=123 \
CANVAS_API_KEY=... \
CANVAS_BASE_URL=https://your-institution.instructure.com \
CANVAS_SANDBOX_WRITE_ENABLED=1 \
uv run python -m pytest tests/integration/test_module_items.py -m integration
```

### Architecture

```text
CLI (Typer) -> services (async) -> core (HTTP client, config, cache)
```

- `src/dauber/core/`: HTTP client, settings, Canvas cache, config files
- `src/dauber/services/`: async Canvas business logic
- `src/dauber/cli/`: Typer commands, async bridge, output formatting
- `tests/services/`: service tests, mocked at Canvas client layer
- `tests/cli/`: CLI tests, mocked at service layer

## License

See [LICENSE](LICENSE).
