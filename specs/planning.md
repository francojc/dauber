# Development Project Planning

**Project:** dauber
**Status:** v0.1.19 published to PyPI (2027-01-02 UTC); next: v0.1.20 (legacy skill repair, grade-overwrite guard; release pending), then v0.2.0 (batch 3)
**Last Updated:** 2027-01-02

## Project Overview

### Software Description

- **Application Type:** CLI tool
- **Target Platform:** macOS / Linux (cross-platform Python)
- **Primary Language:** Python 3.11+
- **Key Libraries/Frameworks:** Typer, httpx, pydantic, pydantic-settings,
  rich, python-dateutil, tomli-w

### Problem Statement

- Canvas LMS operations (grading, course management, assignments) lack
  a terminal-native interface for scripting and automation.
- The canvas-mcp project proves the business logic works but couples it
  to FastMCP, limiting use outside MCP-aware clients.
- Instructors and Claude Code skills need a composable CLI that pipes
  JSON, runs in scripts, and works from any terminal.

### Goals and Non-Goals

#### Goals

- [x] Full Canvas API coverage for common instructor workflows
      (courses, assignments, rubrics, grading, modules, discussions)
- [x] Four output formats: table (human), JSON (machine), plain (simple),
      CSV (pipeable)
- [x] Scriptable and composable -- exit codes, stderr for errors,
      stdout for data
- [x] Usable as a backend for Claude Code assess/* skills via
      `dauber <cmd> --format json`
- [x] Native support for Pi coding agent via Agent Skills format
      (`.pi/skills/`) alongside the existing Claude Code format
- [x] Export Canvas Classic Quiz reports (Student Analysis CSV) via
      `dauber quizzes`

#### Non-Goals

- No GUI or TUI beyond formatted terminal output
- No MCP integration -- dauber is a standalone CLI
- No audit logging or sandbox config (canvas-mcp concerns)
- No runtime dependency on canvas-mcp (reference only)

## Architecture and Design

### High-Level Architecture

- **Pattern:** CLI pipeline
- **Data Flow:** `Typer CLI -> services (async) -> core (HTTP, config, cache)`
- **Key Components:**
  - Core: `CanvasClient` (httpx), `Config` (pydantic-settings),
    `CourseCache` (code/ID mapping)
  - Services: async functions per Canvas entity, raise `CanvasError`
  - CLI: Typer commands that bridge async, format output, handle errors

### External Dependencies

- **APIs and Services:** Canvas LMS REST API
- **Data Sources:** Canvas API via httpx, local course cache
- **Build Tools:** uv (package manager), hatchling (build backend),
  ruff (linting/formatting)

### Technical Constraints

- Python 3.11+ required (asyncio improvements, ExceptionGroup)
- Canvas API rate limits: retry with backoff on HTTP 429
- Canvas API token required via environment variable
- Canvas rubric grading uses bracket-notation form data encoding


### Initial Build Phases (Phase 0–6)

### Phase 0: Scaffolding (COMPLETE)

- [x] Create pyproject.toml with hatchling build and entry point
- [x] Set up src/dauber/ directory structure (core, services, cli)
- [x] Create Typer app skeleton with --version, --test, --config
- [x] Implement async bridging and output formatting
- [x] Verify `uv sync && uv run dauber --help`

### Phase 1: Core Layer (COMPLETE)

- [x] Implement Config (pydantic-settings, env var loading)
- [x] Implement CanvasClient (httpx, pagination, retry on 429)
- [x] Implement CourseCache (bidirectional code/ID mapping)
- [x] Create CLI context (lazy init of client, cache, config)
- [x] Unit tests for core modules (24 tests)

### Phase 2: Courses (Proving Ground) (COMPLETE)

- [x] Implement courses service (list, details, enrollments)
- [x] Implement courses CLI commands
- [x] Service tests with mocked client
- [x] CLI tests with mocked services

### Phase 3: Assignments + Rubrics + Grading (COMPLETE)

- [x] Assignments service (list, get, create, update) with HTML stripping
- [x] Assignments CLI (list, show, create, update)
- [x] Rubrics service (list, get, create, parse_rubric_csv, attach_rubric)
- [x] Rubrics CLI (`dauber rubrics list|show|create|import|attach`)
- [x] Grading service (submissions, get, submit grade, submit rubric grade)
- [x] Grading CLI (submissions, show, submit, submit-rubric)
- [x] Tests: 14 assignments svc, 8 rubrics svc, 10 grading svc,
  13 assignments CLI, 10 grading CLI (99 total)

### Phase 4: Assessment Workflow (COMPLETE)

- [x] Assessment service: fetch_assignment_with_rubric,
  fetch_submissions_with_content, build_assessment_structure,
  load/save/update_assessment, get_assessment_stats,
  submit_assessments
- [x] Assessment CLI: `dauber assess setup|load|update|submit`
- [x] Setup builds full assessment JSON (metadata + rubric + submissions)
- [x] Submit uses dry-run by default, requires --confirm
- [x] Tests: 22 service, 12 CLI (133 total)

### Phase 5: Modules, Pages, Discussions (COMPLETE)

- [x] Modules service (list, get, create, update, delete) and CLI
- [x] Pages service (list, get, create, update, delete) and CLI
  (slug-based identification, HTML stripping)
- [x] Discussions service (list, get, create, update) and CLI
  (announcements, HTML stripping)
- [x] All three sub-apps registered in app.py
- [x] Tests: 14 modules svc, 11 modules CLI, 15 pages svc,
  12 pages CLI, 15 discussions svc, 12 discussions CLI (210 total)
- Student commands deferred (not needed for instructor workflows)

### Phase 6: Polish (COMPLETE)

- [x] Wire --test and --config callbacks (done in Phase 1)
- [x] Migrate assess/* skill commands from MCP to dauber CLI
- [x] Add `dauber commands install` CLI for distributing skill commands
- [x] `dauber config` sub-app (init, global, show)
- [x] Live smoke test against Canvas API (all 17 commands passed)
- [x] Bug fix: --test event loop crash
- [x] Shell completion support (Typer built-in --install-completion)
- [x] README with full CLI reference and "Extending with AI" section
- [x] Final documentation pass

### Incremental Releases (v0.1.x)

### v0.1.2: XDG Configuration (COMPLETE)

- [x] Global config respects `$XDG_CONFIG_HOME` (default `~/.config`)
- [x] Local config moved from `.claude/course_parameters.yaml` to
      `./dauber/config.toml` (TOML, not YAML)
- [x] `--defaults` flag on `dauber config global` for non-interactive setup
- [x] `dauber commands install` covers all 6 command groups
- [x] pyyaml dependency removed

### v0.1.3: Config-Driven Defaults (COMPLETE)

- [x] `course` argument optional on all commands — falls back to
      `canvas_course_id` in local/global config
- [x] `resolve_course()` and `resolve_assess_defaults()` helpers in
      `cli/_config_defaults.py`
- [x] `assess setup` options read defaults from config
- [x] `grading submissions` and `grading show` read `anonymize` from
      config
- [x] Tests for config-resolution helpers (254 tests total)

### v0.1.4: Course Option Fix (COMPLETE)

- [x] Changed `course` from positional `Argument` to named
      `--course`/`-c` `Option` across all 29 commands in 7 CLI modules
- [x] Fixes greedy positional parsing where required args were
      swallowed by optional `course` (Issue #6)
- [x] Updated all CLI tests to use `--course` flag

### v0.1.5: Output and Usability Improvements (COMPLETE)

- [x] Add `--format csv` output format for pipeable tabular data
      (Issue #8). Header row + data rows via `csv.writer` to stdout.
      262 tests passing.
- [x] Change `grading submit-rubric` `assessment_json` argument from
      inline JSON text to a file path (Issue #9). Reads and parses
      JSON from the specified file with file-not-found and invalid-JSON
      error handling.

### v0.1.6: Rubrics Subcommand (milestone — not released)

Internal milestone label. Work landed on main, but was never git-tagged
nor published to PyPI as a discrete release; shipped in v0.1.8 (the first
PyPI release).

- [x] `dauber rubrics` sub-app replacing `assignments rubrics|rubric`
- [x] `rubrics list` — list all course rubrics
- [x] `rubrics show <id>` — show rubric by direct ID (no assignment needed)
- [x] `rubrics create --file <path>` — create rubric from JSON file
- [x] `rubrics import --csv <path>` — create rubric from Canvas wide-format CSV
- [x] `rubrics attach <rubric_id> <assignment_id>` — associate rubric with
      assignment via `PUT` with `rubric_association` body
- [x] `parse_rubric_csv` service: positional CSV parsing, validates columns
      and numeric points, handles variable-length rating triplets
- [x] `attach_rubric` service: wraps Canvas PUT endpoint, raises CanvasError
- [x] `.claude/commands/rubrics/create.md` skill: CSV/JSON/guided paths,
      capture rubric ID, offer attach, suggest `/assess:setup`
- [x] `assignments/create.md` Step 5 simplified: hands off to `/rubrics:create`
- [x] DOCX/PDF attachment text extraction in assessment service:
      `_extract_attachment_text()` downloads and parses `.docx`/`.pdf`
      attachments; submission fetch includes `attachments` param so
      file-upload submissions appear in assessment JSON
- [x] `python-docx` and `pypdf` added as runtime dependencies
- [x] Fix: `rubrics` added to `_COMMAND_GROUPS` so `dauber commands install`
      copies `rubrics/create.md` to the target commands directory
- [x] 288 tests total, ruff clean

### v0.1.7: Pi Agent Skills Support (milestone — not released)

Internal milestone label. Work landed on main (commit 8f6d594), but was
never git-tagged nor published to PyPI as a discrete release; shipped in
v0.1.8 (the first PyPI release).

Add native support for the Pi coding agent harness alongside existing
Claude Code slash-command support. Ship both formats in the repo
(Option A) and extend `dauber commands install` with a `--pi` flag.

- [x] Add `.pi/skills/` directory with pre-converted `SKILL.md` files
      for all 11 commands (assess-setup, assess-ai-pass, assess-refine,
      assess-submit, assignments-create, content-publish, course-overview,
      course-setup, discuss-announce, grading-overview, rubrics-create)
- [x] Extend `cli/commands.py`: add `--pi` and `--global` flags,
      `_install_pi_skills()` helper, refactor existing Claude path into
      `_install_claude_commands()` for symmetry
- [x] `--pi` defaults to local install (`./.pi/skills/` in cwd);
      `--global` installs to `~/.pi/agent/skills/`
- [x] Mutual-exclusion validation: `--pi` and `--local` are incompatible;
      `--global` is only valid with `--pi`
- [x] 6 new tests in `tests/cli/test_commands.py` covering local, global,
      skip-existing, overwrite, and both validation errors
- [x] 294 tests total, ruff clean

#### CLI interface (new behaviour)

```
dauber commands install              # Claude → ~/.claude/commands/ (unchanged)
dauber commands install --local      # Claude → ./.claude/commands/ (unchanged)
dauber commands install --pi         # Pi     → ./.pi/skills/       (new)
dauber commands install --pi --global# Pi     → ~/.pi/agent/skills/ (new)
```

#### Pi skill naming convention

Each Claude `{group}/{file}.md` maps to a `{group}-{file}/SKILL.md`
directory with a minimal frontmatter header (`name`, `description`).
Body content is copied verbatim — the instructions call `dauber` CLI
commands which work identically under either harness.

### v0.1.8: Rename, PyPI Publish, CI (COMPLETE)

- [x] Package renamed from `easel` to `dauber` – all internal imports,
      entry points, config paths, and documentation updated
- [x] First public release published to PyPI
- [x] `pyproject.toml` expanded with description, license, authors,
      keywords, classifiers, and `[project.urls]`
- [x] `LICENSE` (MIT) added
- [x] `justfile` with setup, dev, quality, test, build/release, Nix,
      and utility recipes
- [x] `.github/workflows/ci.yml`: lint, type-check, test (Python 3.11
      + 3.12), build, and trusted-publisher PyPI publish on release
- [x] PDF text extraction fix: `_normalize_extracted_text()` collapses
      inter-word newlines from `pypdf` positional layouts
- [x] Assessment JSON written with `ensure_ascii=False` for UTF-8 literals
- [x] Discussion topic submissions added to assessment service
- [x] AGENTS.md replaces CLAUDE.md

### v0.1.9: Quality Baseline + Module Item CRUD (COMPLETE)

- [x] Configure and document coverage reporting; first baseline: 90%
- [x] Add module item CRUD service functions and CLI commands under
      `dauber modules items`
- [x] Support Page (`--page-url`), Assignment/Discussion/File
      (`--content-id`), ExternalUrl (`--url`), and SubHeader items
- [x] Add opt-in read-only integration-test scaffold for Canvas sandbox checks
- [x] 311 unit tests passing; integration tests skipped by default

### v0.1.10: Release Verification and Compatibility Fixes (COMPLETE)

Git-tagged and documented, but **not published to PyPI** — PyPI jumped
0.1.9 to 0.1.11, whose publish carried these fixes upstream.

- [x] Add Pyright to development dependencies and CI type checking
- [x] Make module-item creation validation consistent across supported Typer/Click versions
- [x] Verify module-item CRUD against a live Canvas sandbox; cleanup temporary module and item
- [x] 311 unit tests passing; 41 module CLI/service tests passing

### v0.1.11: ExternalUrl CRUD — initial release (COMPLETE)

- [x] Initial ExternalUrl module-item CRUD released to PyPI from a side
      commit (5b0d0d6), not on main
- [x] Superseded by v0.1.12's refined implementation on main; tag kept for
      PyPI release integrity

### v0.1.12: Module Item ExternalUrl + Form Encoding (COMPLETE)

- [x] ExternalUrl module-item CRUD; CLI `--url` maps to Canvas `external_url`
- [x] Module-item create/update use bracket-notation form encoding (was JSON)
- [x] `--publish` routes through the update endpoint; the create endpoint
      ignores `published`
- [x] Guarded live-sandbox coverage for ExternalUrl ops; integration test
      renamed `test_module_external_url.py` → `test_module_items.py`
- [x] On main, this refines the initial v0.1.11 ExternalUrl release

### v0.1.13: Assignment Group Metadata (COMPLETE)

- [x] `assignments list` and `assignments show` output includes Canvas
      assignment-group ID, name, and weight

### v0.1.14: Assignment Availability Windows + Classic Quiz Reports (TAGGED)

GitHub release failed CI; not published to PyPI. Features carry forward into v0.1.15.

Availability windows (implemented — sandbox verified 2026-09-15, course `4341`):

- [x] Add `--unlock-at` and `--lock-at` to `assignments create` and `update`
- [x] Include `unlock_at`, `due_at`, and `lock_at` in assignment list, show,
      create, and update output; table order: unlock, due, lock
- [x] Validate ISO 8601 input and supplied temporal ordering
      (`unlock_at <= due_at <= lock_at`)
- [x] Add explicit `--clear-unlock-at`, `--clear-due-at`, and `--clear-lock-at`
      flags; omitted date options leave existing values unchanged
- [x] Add service, CLI, and opt-in Canvas-sandbox tests for create, update, and
      clearing availability dates

Classic Quiz reports (implemented — verified live on course `74806`;
full spec in
`specs/dauber-quiz-report-export-spec.md`):

- [x] Probe live Canvas quiz-report API on course `74806` (done 2026-09-16;
      shapes recorded in the feature spec)
- [x] `services/quizzes.py`: paginated quiz discovery, assignment→quiz
      resolution via `assignment_id`, report CRUD, polling of both report
      (`file`) and `progress_url` (`workflow_state`) with 1s→10s backoff and a
      5-minute default timeout
- [x] `cli/quizzes.py`: `quizzes list|show|resolve-assignment` plus nested
      `quizzes reports list|create|show|download`
- [x] Reuse-vs-regenerate policy: same `report_type` and
      `includes_all_versions`, `file` present, attachment fetchable (404 →
      re-POST once)
- [x] Safe output: filename derived from stripped quiz title (`display_name`
      fallback), directory creation, overwrite refusal, temp-file + atomic
      rename, byte-preserving write
- [x] New Quizzes detection with actionable error; progress output to stderr so
      JSON/CSV stdout stays machine-readable
- [x] Service + CLI tests (43 new); README, CHANGELOG, and spec sync
- [x] Acceptance run: all seven Fall 2025 autoevaluaciones exported from
      course `74806` with the expected filenames

Verified API behaviour (course `74806`, 2026-09-16) that shapes the checklist:
`POST .../reports` is get-or-create (regenerate = another POST); completion
appears as a `file` key on the report; failure and its message appear only on
`progress_url`; `file.filename` is generic, `display_name` keeps `:` and stray
whitespace, so filenames derive from the stripped quiz title; generation took
~26s for a small survey.

Resolved decisions (see implementation.md decision log): `--force` overwrites
the output file, `--regenerate` re-POSTs; positional `QUIZ_ID` is optional and
mutually exclusive with `--assignment`.

### v0.1.15: CI Fixes + PyPI Release Recovery (COMPLETE)

- [x] Fix ANSI-sensitive assignment validation assertions
- [x] Keep JSON output free of Rich styling, with forced-color regression coverage
- [x] Bump package and runtime versions to 0.1.15
- [x] Tag the validated commit and publish a GitHub release to trigger PyPI publishing (2026-09-18)
- [x] Confirm trusted-publisher upload succeeds; includes v0.1.14 features (0.1.15 on PyPI)

A push build does not publish. Preserve the existing v0.1.14 tag; release v0.1.15 from the fixed commit instead of rerunning the failed old release.

### v0.1.16: Skill Packaging Fix + Pi Skills Batch 1 (COMPLETE – published 2026-12-03)

Spec: `specs/dauber-pi-skills-spec.md`. Branch `feat/pi-skills`, committed as `3ff52ab`. Release mapping decided 2026-12-03: ship the packaging fix with batch 1 now (it repairs a command that has been broken for every PyPI user); everything else moves to v0.1.17+.

Packaging and skills (batch 1):

- [x] Bundle `.pi/skills` and `.claude/commands` into the wheel (`dauber/_bundled/`) so `commands install` works from PyPI installs
- [x] Pi install discovers skill directories and copies them whole (scripts, references)
- [x] Core skill `dauber` (conventions, `scripts/context.py` preflight, `references/commands.md`)
- [x] Workflow skill `canvas-announcements` (ported from spa282; config-driven course, duplicate checks, JSONL audit log); legacy `discuss-announce` Pi skill removed
- [x] Live vetting in spa282 (read-only, 2026-12-03): preflight, preview, `--check-remote` duplicate hit, publish guard before Canvas calls. Publish test deferred to a real announcement or sandbox `4341`
- [x] Commit (single commit `3ff52ab` instead of the planned two)
- [x] Version bump, CHANGELOG release section, wheel smoke test
- [x] PR #10 rebase-merged, tag `v0.1.16`, GitHub release; PyPI publish succeeded

### v0.1.17: Credential Command + Announcement Operations + Pi Skills Batch 2 (COMPLETE – published 2026-12-03)

PR #11 (rebase-merged), tag `v0.1.17`, PyPI 2026-12-03. Scope revised during development: batch 2 folded in from the planned v0.1.18.

Release:

- [x] CHANGELOG section, version bump, wheel smoke test (`uvx --isolated`: 13 skills + 6 scripts, `pass` credentials, clean no-host error)
- [x] 506 unit + 7 sandbox integration tests; CI green on PR and release

Credential sourcing (design in `specs/dauber-pi-skills-spec.md`, "Credential command"):

- [x] `canvas_api_key_command` in global config (e.g. `pass show API/CANVAS_API_KEY`); `CANVAS_API_KEY` env still wins
- [x] `canvas_base_url` in global config (env still wins); no default host (error)
- [x] Clean error (not traceback) when no key source works
- [x] `config global` prompts / `--defaults` support for the new keys; `config init` prompts for missing ones and writes them to the global config; `context.py` reports the key *source*
- [x] Update `dauber` skill credentials section; `_env.sh` becomes optional

Announcement CLI operations:

- [x] Extend discussion-topic create/update with announcement scheduling
      (`--delayed-post-at`) and locking (`--lock-at`), plus `--clear-*` on
      update; verified live in sandbox `23788` (2026-12-03)
- [x] Add `--message-file` for safe long or shell-sensitive announcement bodies
- [x] Return and display `delayed_post_at`, `lock_at`, `pinned`, and `html_url`
- [x] Date edits preserve draft state (Canvas auto-publishes drafts otherwise)
- [ ] Add useful announcement-list filters after migration use confirms need
      (`--published/--unpublished`, `--search`) – deferred, no demand yet
- [x] Update `canvas-announcements` helper to use `--message-file` and scheduled
      publication (`--post-at`, `--lock-at`); verified live in `23788` (student
      view hidden until post time)
- [x] `discussions show`: add `message_html` field (decided 2026-12-03; keep stripped `message` for compatibility)
- [x] `config show` honours `--format json`
- [x] Add mocked service/CLI tests and opt-in Canvas-sandbox mutation tests (`tests/integration/test_announcements.py`)

#### Pi Skills Batch 2 (part of v0.1.17)

Spec: `specs/dauber-pi-skills-spec.md` (S3, S7, S8, S10). Each replaces its legacy Pi skill.

- [x] `canvas-pages` (S3): Markdown/HTML → idempotent create/update keyed by `page_id` → diff preview → optional module placement; replaced `content-publish`; live-tested in `23788`
- [x] `canvas-gradebook-sync` (S7): CSV + TOML map → email join → dry run with plan id → apply approved plan; drift, decrease, unpublished guards; live-tested in `23788`
- [x] `canvas-assignments` (S8): Markdown + TOML front matter → idempotent create/update → rubric attach; replaced `assignments-create`; live-tested in `23788` (found and fixed broken `rubrics attach`)
- [x] `canvas-course-setup` (S10): course pick, `config init --no-input --set`, `.gitignore` hardening, stale-link report; replaced `course-setup`; live-tested in `23788`
- [x] CLI gap: `pages --body-file` (+ `body_html`, `page_id`, `html_url`)
- [x] CLI gap: assignment description and group flags (+ `assignments groups`, `update --types`)
- [x] CI tests for skill helper scripts (stub `dauber` on PATH): `tests/skills/`; CI lints `.pi/skills/`

### v0.1.18: Audit Logs Folder (COMPLETE – published 2026-12-03)

User decision: separate logs folder. Spec: `specs/dauber-pi-skills-spec.md`, *Audit logs*.

- [x] `dauber/logs/` per course repo: `announcements|pages|assignments|setup.jsonl`, `gradebook/sync-<time>.jsonl`
- [x] Records keyed by project-relative source path (fixes same-name collisions in pages/assignments)
- [x] Legacy `.canvas-*.jsonl` merged on read, copied on first write; previews never write
- [x] `canvas-course-setup` gitignores `dauber/logs/gradebook/`; `context.py` reports the folder and warns when not ignored
- [x] Docs: skills, README, AGENTS.md, CHANGELOG; 8 new tests (74 in `tests/skills/`); live run in sandbox `23788`

### v0.1.19: Repo-Local Skill Install (COMPLETE – published 2027-01-02 UTC)

User decision 2026-12-06. Spec: `specs/dauber-pi-skills-spec.md`, *Skill install (v0.1.19)*.

- [x] Move canonical skills `.pi/skills/` → `.agents/skills/`; bundle as `dauber/_bundled/skills`; CI lint path; remove the one Pi-specific mention
- [x] `dauber skills install [--claude] [--force] [--dry-run]` into the course repo only (never home); manifest `.agents/skills/.dauber-skills.json`; `metadata.dauber-version` stamped at install
- [x] Upgrade semantics: replace unmodified, remove dropped, protect local edits, never touch non-dauber skills
- [x] `--claude`: per-skill relative symlinks in `.claude/skills/`
- [x] `dauber skills status`; stale-skill warning on stderr for every command (opt-out); same report in `context.py`
- [x] `commands install` deprecated alias for one release; delete `.claude/commands/`
- [x] Committing installed skills left to the user (documented, not enforced)
- [x] Verify in Pi and one Claude Code session; wheel smoke test

### v0.1.20: Repair Legacy Skills (IMPLEMENTED – release pending; approved 2027-01-02)

Why before v0.2.0: the 7 legacy skills are broken today, `canvas-assess` is planned last, and until then there is no working grading skill. The CI check also protects every batch 3 skill.

- [x] CI test: extract each `dauber` command from skill Markdown and check it against the Typer command tree (command, options, argument count) without running it; confirm it fails on the current skills first
- [x] Fix command syntax in the 7 legacy skills: global `--format json`, named `--course`, plain `dauber` instead of `uv run dauber`
- [x] Replace `/assess:*` references with skill names, and `.claude/assessments/` and `.claude/state/` with a gitignored `dauber/assessments/` (student data; check the `assess setup` default path and `canvas-course-setup` ignore entries together)
- [x] Sandbox `23788`: run `assess setup` → `update` → `submit` dry run with `[dauber-test]` content
- [x] No new skills and no redesign; `canvas-assess` still replaces `assess-*` in v0.2.0
- [x] Added during the work: `assess submit` skips students already graded in Canvas (the `overwrite_existing` parameter was accepted but ignored), `--overwrite-graded`, course/assignment check, dry run from live Canvas state

### v0.2.0: Agent Skill Reset (PLANNED)

Proposed order (2027-01-02): S4 `canvas-snapshot` (read-only; feeds the others) → S6 `canvas-rubrics` → S5 `canvas-dates` → S9 `canvas-quiz-reports` → S2 `canvas-assess` (grades, last). One PR per skill, each removing the legacy skill it replaces.

Includes Pi skills batch 3 (S2 `canvas-assess`, S4 `canvas-snapshot`, S5 `canvas-dates`, S6 `canvas-rubrics`, S9 `canvas-quiz-reports`) and removal of all remaining legacy skills.


- [ ] Audit bundled skills; retain assessment workflow and only repeatedly used
      orchestration skills
- [ ] Remove or stop bundling thin CLI wrappers with little added value
- [ ] Make CLI complete, safe, file-friendly, and scriptable; treat skills as
      optional harness adapters rather than primary product API
- [x] Replace independently maintained Claude/Pi copies with one canonical
      source: moved to v0.1.19 (`.agents/skills/`, repo-local install, Claude symlinks)
- [ ] Remove the deprecated `commands install` alias
- [x] Add CI smoke tests for every embedded `dauber` command invocation (v0.1.20)
- [x] Repair all positional-course invocations to use `--course` (v0.1.20)

## Resources and Requirements

### Development Environment

- Python 3.11 via nix flake
- uv for package management and virtual environment
- ruff for linting and formatting
- direnv for automatic environment activation

### Infrastructure

- Local CLI tool -- no hosting required
- No CI/CD initially (single developer)
- Distribution via `uv pip install -e .`

### Collaboration

- Solo development with Claude Code assistance
- Feature branches, rebase workflow, squash merges

## Risk Assessment

### Technical Risks

- Canvas API changes could break assumptions copied from canvas-mcp.
  Mitigation: test against live API early (Phase 2).
- Async bridging in Typer can be tricky. Mitigation: isolate in
  `_async.py` decorator, test thoroughly.
- Rate limiting during batch grading. Mitigation: backoff in
  CanvasClient, respect 429 headers.

### Scope Risks

- Feature creep from canvas-mcp's full feature set. Guardrail:
  one-category-per-PR approach, defer non-essential entities.
- Assessment workflow complexity. Mitigation: Phase 4 is self-contained,
  can ship without it.
- Agent-skill duplication can drift from CLI interfaces. Mitigation: canonical
  source, generated harness adapters, and CI command-invocation smoke tests.
- Agent-driven Canvas writes (announcements, grades) are student-visible and
  not reversible in practice. Mitigation: every skill write goes through
  preview → explicit approval → guarded `--confirm` helper → audit log;
  helpers check guards before any Canvas call.
- Canvas quiz reports generate asynchronously (~26s observed) and their
  attachments expire. Mitigation: poll report + progress with backoff, reuse
  only completed reports, and regenerate automatically when the attachment
  returns 404.

## Success Metrics

### Functional Criteria

- [x] `dauber courses list` returns live data in all three formats
- [x] `dauber assignments list <course> --format json` works for skills
- [x] All implemented commands have service + CLI tests passing

### Quality Criteria

- [x] ruff check and ruff format pass with no warnings
- [x] Test coverage measured (90% baseline for v0.1.9)
- [x] No critical defects in core HTTP/auth handling

### Adoption Criteria

- [x] assess/* skills can call dauber via Bash instead of MCP tools
- [x] `dauber --help` documents all available commands
- [x] Setup requires only `uv pip install -e .` and a Canvas API token
- [x] Pi users can install skills with `dauber commands install --pi`
      and use them without manual format conversion
- [x] `commands install --pi` works from a PyPI install (broken through 0.1.15;
      fixed in 0.1.16)
- [~] Course repos drop project-local Canvas scripts in favour of bundled skills (spa282: project skill copies removed 2026-12-03; `scripts/canvas/*` and `_evaluaciones/cuaderno/scripts/dry-run.py` remain until batch 3 / user switch)
      (spa282 as reference user)
