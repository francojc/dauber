# Development Project Progress

**Project:** dauber
**Status:** v0.1.19 published to PyPI (2027-01-02 UTC); next: v0.1.20 (legacy skill repair, grade-overwrite guard; release pending), then v0.2.0 (batch 3)
**Last Updated:** 2027-01-02

## Current Status Overview

### Development Phase

- **Current Phase:** v0.1.19 released; v0.1.20 implemented, release pending (see `specs/planning.md`); then v0.2.0 – batch 3 skills and legacy removal
- **Phase Progress:** v0.1.17 (credential command, announcement operations, Pi skills batch 2) and v0.1.18 (audit logs in `dauber/logs/`) released to PyPI 2026-12-03; v0.1.19 (repo-local skill install) 2027-01-02 UTC. v0.2.0 not started. Skill roadmap in `specs/dauber-pi-skills-spec.md`.
- **Overall Project Progress:** Phases 0–6 + v0.1.0–v0.1.19 milestones
  complete; published on PyPI as 0.1.8, 0.1.9, 0.1.11–0.1.13, 0.1.15–0.1.19

### Recent Accomplishments

- Phase 0 complete: pyproject.toml, src/dauber/ package structure,
  Typer app skeleton, async bridge, output formatting, CanvasError
- Phase 1 complete: Config (pydantic-settings), CanvasClient (httpx
  async with pagination and 429 retry), CourseCache (bidirectional
  code/ID mapping), DauberContext (lazy init), --test and --config
  callbacks wired to real implementations, 27 tests passing, ruff clean
- Phase 2 complete: Courses service (list_courses, get_course,
  get_enrollments), courses CLI sub-app (list, show, enrollments),
  service tests mocking CanvasClient, CLI tests mocking services,
  44 tests passing, ruff clean
- Phase 3 complete: Assignments service (list, get, create, update),
  rubrics service (list, get, bracket-notation form builder), grading
  service (submissions, get, submit grade, submit rubric grade),
  assignments CLI (list, show, create, update, rubrics, rubric),
  grading CLI (submissions, show, submit, submit-rubric),
  99 tests passing, ruff clean
- Phase 4 complete: Assessment service (fetch assignment+rubric, fetch
  submissions with content, build/load/save/update assessment JSON,
  stats, submit approved assessments to Canvas), assessment CLI
  (setup, load, update, submit with dry-run), 133 tests passing,
  ruff clean
- Phase 5 complete: Modules service (list, get, create, update,
  delete), pages service (list, get, create, update, delete with
  slug-based IDs), discussions service (list, get, create, update
  with announcement support), CLI sub-apps for all three, HTML
  stripping in pages and discussions, 210 tests passing, ruff clean

### Recent Accomplishments (v0.1.19 – 2027-01-02)

- v0.1.19 repo-local skill install: released (PR #14). Verified 2027-01-01 from built wheels in clean environments outside the checkout, with a mock 0.1.19 wheel for upgrades:
  - Install: 13 skills bundled and installed; dry run writes nothing; rerun is a no-op; nothing written to home; `--claude` links resolve
  - Upgrade: unmodified skills replaced, dropped skills and their links removed; local edits block the whole upgrade with nothing written; `--force` overrides; non-dauber skills untouched
  - Warnings: older, newer, legacy `.pi/skills/`, and corrupt-manifest notices go to stderr only; `DAUBER_NO_SKILL_CHECK=1` and local `skill_check = false` silence them
  - Discovery: all 13 project skills listed by Pi 1.12.0 and Claude Code 2.1.358 (discovery only; no skill workflow was run). Codex not checked
  - Unit tests: 552 passing (after the corrupt-manifest fix); Ruff and Pyright clean; 7 live integration tests not run

### Recent Accomplishments (v0.1.18 – 2026-12-03)

- Audit logs consolidated in `dauber/logs/` per course repo (user decision);
  path-keyed records; legacy logs imported once; `gradebook/` gitignored;
  `context.py` reports the folder and warns when grade logs are not ignored
- Verified Claude Code can read the same `SKILL.md` folders (commands merged
  into skills; `${CLAUDE_SKILL_DIR}`); recommendation recorded, not built

### Recent Accomplishments (v0.1.17 – 2026-12-03)

- Credential command: `CANVAS_API_KEY` → `CANVAS_API_KEY_COMMAND` → global
  `canvas_api_key_command` (`pass show API/CANVAS_API_KEY`); global
  `canvas_base_url`; no default host (breaking); clean missing-credential
  error; `config init` prompts for missing keys; `config init --no-input --set`
- Announcement operations: `--message-file`, `--delayed-post-at`, `--lock-at`,
  clears, `message_html`, schedule/URL projections; date edits keep drafts
  unpublished
- CLI gaps closed: `pages --body-file`/`body_html`, assignments
  `--description[-file]`/`--group`/`update --types`/`assignments groups`,
  enrollments `roles`/`is_test_student`, JSON output for `config show` and
  deletes, literal `[brackets]` in tables
- **Fixed `rubrics attach`**, broken since it was added: Canvas accepted
  `PUT /rubrics/:id` and did nothing. Now `POST /rubric_associations` with
  confirmation and a live regression test
- Pi skills batch 2: `canvas-course-setup`, `canvas-pages`,
  `canvas-assignments`, `canvas-gradebook-sync`; legacy `course-setup`,
  `content-publish`, `assignments-create` removed; `canvas-announcements`
  gained scheduling
- `tests/skills/` (63 tests, stub `dauber`/`pandoc`); CI lints `.pi/skills/`;
  integration tests share gating and resolve credentials like the CLI
- Sandbox moved to `23788`; 7 integration tests pass there
- Global skills refreshed from PyPI 0.1.17 (stale legacy copies removed);
  spa282 dropped its project copies of dauber skills (commit `10ca953`, not
  pushed) and now uses the global install
- 506 unit tests, ruff + pyright clean; wheel smoke-tested with `uvx --isolated`

### Recent Accomplishments (v0.1.16 – 2026-12-03)

- Diagnosed `dauber commands install --pi` failure on PyPI 0.1.15
  (`Source not found: …/python3.14/.pi/skills/assess-setup/SKILL.md`): wheel
  contained only `src/dauber`. Claude install path had the same latent bug.
- Fixed packaging: hatch `force-include` bundles `.pi/skills` and
  `.claude/commands` under `dauber/_bundled/`; `commands.py` resolves bundled
  first, repo tree second; Pi skills discovered and copied as whole directories.
  Verified by building the wheel and installing with `uvx --isolated`.
- Brainstormed skill catalog from spa282 course use (11 candidates, 3 batches);
  recorded in `specs/dauber-pi-skills-spec.md`
- Added core skill `dauber` (SKILL.md, `scripts/context.py`,
  `references/commands.md`)
- Ported `canvas-announcements` from spa282: config-driven course, guard
  checked before Canvas calls, local + remote duplicate detection, JSONL audit
  log; removed legacy `discuss-announce` Pi skill
- Verified helper guards with a stub `dauber` on PATH; `pi -p --skill …` loads
  both skills without warnings
- README, CHANGELOG (Unreleased), AGENTS.md updated
- 366 unit tests passing, 4 deselected; ruff clean (including `.pi/skills`)
- Live read-only vetting in spa282 (course `83356`): `context.py --require
  pandoc` merges config and finds `_env.sh`; announcement preview renders;
  `--check-remote` flags the posted welcome announcement (id 496007);
  `--publish` without `--confirm` exits 2 before any Canvas call
- Release mapping decided: ship packaging fix + batch 1 alone as v0.1.16;
  announcement operations and credential command move to v0.1.17

### Recent Accomplishments (v0.1.6)

- `rubrics import --csv <path>` command: parses Canvas wide-format CSV
  into title + criteria, creates rubric via existing `create_rubric`
- `rubrics attach <rubric_id> <assignment_id>` command: `PUT` association
  with optional `--use-for-grading`; returns summary dict
- `parse_rubric_csv` service: positional CSV parsing (avoids
  `DictReader` duplicate-header issue), validates rubric name
  uniqueness, numeric points, required columns
- `attach_rubric` service: wraps `PUT /courses/:id/rubrics/:rubric_id`
  with `rubric_association` JSON body, raises `CanvasError` on failure
- `.claude/commands/rubrics/create.md` skill: end-to-end guided workflow
  (CSV / JSON / interactive), captures rubric ID, offers attach,
  suggests `/assess:setup` next
- `assignments/create.md` Step 5 simplified: inline JSON + Option A/B
  replaced with one-line handoff to `/rubrics:create`
- DOCX/PDF attachment text extraction: `_extract_attachment_text()`
  downloads Canvas file attachments and returns plain text for `.docx`
  and `.pdf`; `python-docx` and `pypdf` added as runtime dependencies
- Fix: `rubrics` added to `_COMMAND_GROUPS` so `dauber commands install`
  now installs `rubrics/create.md`
- 288 total tests, all passing, ruff clean

### Recent Accomplishments (v0.1.8)

- Package renamed from `easel` to `dauber` — all internal imports, entry
  points, config paths (`dauber/config.toml`, `~/.config/dauber/config.toml`),
  and documentation updated
- First public release published to PyPI
- `pyproject.toml` expanded with description, license, authors, keywords,
  classifiers, and `[project.urls]` for PyPI metadata
- `LICENSE` (MIT) added
- `justfile` with setup, dev, quality, test, build/release, Nix, and utility recipes
- `.github/workflows/ci.yml`: lint, type-check, test (Python 3.11 + 3.12),
  build, and trusted-publisher PyPI publish on release
- PDF text extraction fix: `_normalize_extracted_text()` collapses
  inter-word newlines from `pypdf` positional layouts into spaces
- Assessment JSON now written with `ensure_ascii=False` — accented and
  non-Latin characters stored as literal UTF-8
- Discussion topic submissions added to assessment service
- AGENTS.md replaces CLAUDE.md

### Recent Accomplishments (v0.1.7)

- `.pi/skills/` directory with 11 SKILL.md files (Pi Agent Skills format)
  converted from all existing Claude Code skill commands
- `dauber commands install --pi` installs skills to `./.pi/skills/`
- `dauber commands install --pi --global` installs to `~/.pi/agent/skills/`
- Mutual-exclusion guards: `--pi`+`--local` and `--global` without `--pi`
- Claude install logic refactored into `_install_claude_commands()` for symmetry
- 6 new tests; 294 total, all passing, ruff clean

### Recent Accomplishments (v0.1.13)

- `assignments list` and `assignments show` output now includes Canvas
  assignment-group ID, name, and weight

### Recent Accomplishments (v0.1.14)

- Live Canvas sandbox verification of assignment availability windows passed
  against course `4341` on 2026-09-15 (create, update, and `null` clears)
- Integration-test environment guards now report only the variables actually
  missing, plus a hint when `CANVAS_SANDBOX_ID` is set instead of
  `CANVAS_SANDBOX_COURSE_ID`
- Added `scripts/probe_quiz_reports.py`: read-only quiz discovery with an
  opt-in `--create` report generation probe
- Probed the live Classic Quiz report API on course `74806` (2026-09-16):
  locked bare-array quiz/report responses, get-or-create `POST`, `file` key as
  the completion signal, `progress_url` as the only failure channel, and the
  assignment→quiz map for all 8 autoevaluaciones
- v0.1.14 scope expanded to include Classic Quiz report export (`dauber
  quizzes`), now implemented; feature spec at
  `specs/dauber-quiz-report-export-spec.md`

### Recent Accomplishments (v0.1.12)

- Guarded live Canvas sandbox coverage for ExternalUrl module-item create,
  show, list, update, and delete operations
- Module-item create/update requests now use Canvas bracket-notation form
  encoding instead of JSON
- ExternalUrl creation maps CLI `--url` to Canvas `external_url`
- Module-item creation with `--publish` publishes through the update
  endpoint; the create endpoint ignores `published`
- Integration test renamed `test_module_external_url.py` →
  `test_module_items.py`; refines the initial v0.1.11 release

### Recent Accomplishments (v0.1.11)

- Initial ExternalUrl module-item CRUD released to PyPI from side commit
  5b0d0d6 (not on main); superseded by v0.1.12's refined version

### Recent Accomplishments (v0.1.10)

Git-tagged and documented, but not published to PyPI — fixes were carried
upstream by the 0.1.11 PyPI publish.

- Added `pyright` development dependency and CI type-check job
- Module-item create validation now returns consistent error messages and exit code 2 across supported Typer/Click versions
- Verified live Canvas sandbox module-item CRUD: created, showed, listed, updated, and deleted a temporary `SubHeader` item; cleanup removed temporary module
- 311 unit tests passing; module-focused suite has 41 passing tests

### Active Work

- v0.1.14 implementation complete: assignment availability windows
  (`unlock_at`, `due_at`, `lock_at`), explicit date clearing, ISO validation,
  unit/CLI tests, and opt-in sandbox coverage.
- Sandbox verification passed 2026-09-15 against course `4341`
  (`CANVAS_SANDBOX_COURSE_ID=4341 CANVAS_SANDBOX_WRITE_ENABLED=1`): all 4
  guarded integration tests pass; 319 unit tests pass, 4 deselected.
- v0.1.14 scope expanded: Classic Quiz report export (`dauber quizzes`) folded
  into this release and implemented. Spec at
  `specs/dauber-quiz-report-export-spec.md`.
- Live quiz-report probe completed 2026-09-16 on course `74806`: response
  shapes, progress endpoint, `file` attachment, and the 8-quiz assignment→quiz
  map recorded in `specs/dauber-quiz-report-export-spec.md`.
- v0.1.14 quiz export implemented 2026-09-16: `services/quizzes.py`,
  `cli/quizzes.py`, 43 new tests, README + CHANGELOG entries; acceptance run
  exported all seven Fall 2025 autoevaluaciones with expected filenames.
- v0.1.15 published to PyPI (GitHub release 2026-09-18).
- v0.1.16 published to PyPI (PR #10, GitHub release 2026-12-03).
- v0.1.17 published to PyPI (PR #11, GitHub release 2026-12-03): credential
  command, announcement operations, Pi skills batch 2.
- v0.1.18 published to PyPI (2026-12-03): audit logs in `dauber/logs/`.
- v0.1.19 published to PyPI (PR #14, 2027-01-02 UTC): repo-local skill install.
- v0.2.0 (next): agent-skill reset (batch 3, legacy removal, canonical
  source, Claude adapters)
- 552 unit tests passing (7 live-sandbox integration tests deselected by
  default)


## Milestone Tracking

### Completed Milestones

- [x] Phase 0: Scaffolding complete -- `dauber --help` works
- [x] Phase 1: Core layer -- config, client, cache tested (27 tests)
- [x] Phase 2: Courses -- service + CLI + tests (44 tests total)
- [x] Phase 3: Assignments + rubrics + grading (99 tests total)
- [x] Phase 4: Assessment workflow (133 tests total)
- [x] Phase 5: Modules, pages, discussions (210 tests total)

### Upcoming Milestones

- [x] v0.1.14: Assignment availability windows and Classic Quiz exports verified; tagged, not published to PyPI (release CI failed)
- [x] v0.1.15: CI assertion and JSON-output fixes; carries v0.1.14 features to PyPI (published 2026-09-18)
- [x] v0.1.16: Skill packaging fix + Pi skills batch 1 (`dauber`, `canvas-announcements`) – published 2026-12-03
- [x] v0.1.17 (published 2026-12-03): Credential command (`canvas_api_key_command`, e.g. `pass`) + announcement operations (`--message-file`, scheduling/locking, richer outputs, `message_html`) + clean missing-credential error + `config show --format json` + Pi skills batch 2 — `canvas-pages`, `canvas-gradebook-sync`, `canvas-assignments`, `canvas-course-setup`
- [x] v0.1.18 (published 2026-12-03): Audit logs in `dauber/logs/`
- [x] v0.1.19 (published 2027-01-02 UTC): Repo-local skill install — `.agents/skills/` canonical, `dauber skills install [--claude]` / `status`, manifest with version + hashes, stale-skill warning, `.claude/commands/` retired
- [ ] v0.1.20 (release pending): Repair the 7 legacy skills; CI check of `dauber` commands embedded in skills
- [ ] v0.2.0: Agent skill reset — batch 3 skills (`canvas-assess`, `canvas-snapshot`, `canvas-dates`, `canvas-rubrics`, `canvas-quiz-reports`), legacy removal, CI command smoke tests
- [x] 0.1.0 release (tagged)
- [x] Phase 6: Polish (shell completion, README, docs) -- complete
- [x] v0.1.10: Pyright type-checking + CI, module-item validation fixes, sandbox CRUD verification — complete
- [x] v0.1.11: Initial ExternalUrl CRUD (off-main side commit) — complete
- [x] v0.1.12: ExternalUrl CRUD + bracket-notation form encoding — complete
- [x] v0.1.13: Assignment-group metadata — complete
- [x] v0.1.1: Anonymize + skill commands (tagged)
- [x] v0.1.2: XDG-compliant config system (tagged)
- [x] v0.1.3: Config-driven defaults (tagged)
- [x] v0.1.4: Course option fix, issue #6 (tagged)
- [x] v0.1.5: CSV output format (#8) + file-based rubric grading (#9)
- [x] v0.1.6: Rubrics subcommand (import CSV, attach, skill, DOCX/PDF extraction) — complete (internal milestone, not released) [x] v0.1.7: Pi Agent Skills support — complete (internal milestone, not released)
- [x] v0.1.8: Rename to dauber, PyPI publish, CI, assessment fixes — complete

### At-Risk Milestones

(none)

## Build and Test Status

### Build Health

- **Last Successful Build:** 2027-01-02 UTC (v0.1.19; release CI green)
- **Build Warnings:** None

### Test Results

- **Unit Tests:** 552 passing on main at v0.1.19 (2027-01-02). Per-module counts below are from v0.1.14 and are stale
  - services: quizzes 21
  - cli: quizzes 22
  - core: config 4, client 11, cache 9, config_files 9
  - services: courses 9, assignments 14, rubrics 18, grading 12,
    assessments 30, modules 14, pages 15, discussions 15
  - cli: courses 9, assignments 9, rubrics 15, grading 14,
    assessments 13, modules 11, pages 12, discussions 12,
    config 8, config_defaults 14, commands 13, output 6
  - smoke: 3
- **Integration Tests:** 7 passing against sandbox course `23788` ("Jerid
  Francom Sandbox 2") on 2026-12-03, credentials via global-config `pass`
  command (earlier runs: `4341`, 2026-09-15). Shared gating in
  `tests/integration/conftest.py`; writes need the `sandbox_write` marker and
  `CANVAS_SANDBOX_WRITE_ENABLED=1`. Skipped by default via
  `addopts = "-m 'not integration'"`; run with `-rs` to surface skip reasons
- **Sandbox `23788`:** free use for `[dauber-test]` content with cleanup
  (approved 2026-12-03). Enrollments: user 1660 (instructor, also formally
  enrolled as student) and Student View test student 21746. Keep the
  pre-existing "Dauber v0.1.12 External URL test" module.
- **Test Coverage:** 90% statement/branch coverage baseline via `uv run python -m pytest --cov=dauber --cov-report=term-missing tests/`

### Open Defects

- **Critical:** 0
- **High:** 0 open. Fixed for v0.1.20: `assess submit --confirm` overwrote existing Canvas grades although the skill and docstring promised protection; all 7 legacy skills shipped commands the CLI rejects
- **Medium:** 0
- **Low:** 0 (misleading corrupt-manifest advice fixed 2027-01-01 for v0.1.19; config JSON, `message_html`, credential traceback, bracket rendering fixed in v0.1.17)

## Feature Progress

### Completed Features

- [x] Typer CLI app with global options (--version, --format, --test, --config)
- [x] Async bridge decorator (`_async.py`)
- [x] Output formatting: table, json, plain, csv (`_output.py`)
- [x] CanvasError exception class
- [x] Config via pydantic-settings (env vars, validation)
- [x] CanvasClient (httpx async, pagination, 429 retry, form data)
- [x] CourseCache (bidirectional code/ID mapping, smart resolution)
- [x] DauberContext (lazy init of config, client, cache)
- [x] --test and --config callbacks (real implementations)
- [x] Courses service: list_courses, get_course, get_enrollments
- [x] Courses CLI: `dauber courses list`, `show`, `enrollments`
- [x] Assignments service: list, get, create, update (with HTML stripping)
- [x] Rubrics service: list, get, bracket-notation form data builder
- [x] Grading service: list submissions, get submission, submit grade,
  submit rubric grade
- [x] Assignments CLI: `dauber assignments list|show|create|update`
- [x] Rubrics CLI: `dauber rubrics list|show|create|import|attach`
- [x] `create_rubric` service: POST with bracket-notation form-data, schema validation
- [x] `parse_rubric_csv` service: Canvas wide-format CSV → (title, criteria)
- [x] `attach_rubric` service: PUT rubric_association for assignment linkage
- [x] `.claude/commands/rubrics/create.md` skill: guided create + attach workflow
- [x] DOCX/PDF attachment text extraction: `_extract_attachment_text()` downloads
  and parses `.docx`/`.pdf` Canvas attachments into plain text for assessment JSON;
  `python-docx` and `pypdf` runtime dependencies added
- [x] `.pi/skills/` directory with 11 SKILL.md files (Pi Agent Skills format)
- [x] `dauber commands install --pi` and `--pi --global` flags
- [x] `_install_pi_skills()` and `_install_claude_commands()` helpers in
  `cli/commands.py`; mutual-exclusion guards for `--pi`/`--local` and
  `--global` without `--pi`
- [x] Grading CLI: `dauber grading submissions|show|submit|submit-rubric`
- [x] Assessment service: fetch assignment+rubric, fetch submissions
  with content, build/load/save/update JSON, stats, submit to Canvas
- [x] Assessment CLI: `dauber assess setup|load|update|submit`
- [x] Commands CLI: `dauber commands install` (copies .claude/commands/assess/*.md)
- [x] Assess skill commands migrated from MCP to dauber CLI (setup, ai-pass, refine, submit)
- [x] Config sub-app: `dauber config init|global|show` with TOML
  file management, XDG support, and global-to-local inheritance
- [x] Live smoke test: all 17 CLI commands verified against Canvas API
- [x] Bug fix: --test callback event loop crash (combined into single
  async function)
- [x] Modules service: list, get, create, update, delete
- [x] Modules CLI: `dauber modules list|show|create|update|delete`
- [x] Pages service: list, get, create, update, delete (slug-based IDs)
- [x] Pages CLI: `dauber pages list|show|create|update|delete`
- [x] Discussions service: list, get, create, update (with announcements)
- [x] Discussions CLI: `dauber discussions list|show|create|update`
- [x] `--anonymize` flag for FERPA-compliant PII stripping
- [x] Expanded `.claude/commands/` with skill commands for assignments,
  content, course, discuss, grading
- [x] `anonymize` field in local config and `dauber config init`
- [x] README `--anonymize` documentation and command signature updates
- [x] `assess:setup` and `course:setup` skill commands updated for anonymize
- [x] Config-driven defaults: `course` argument optional, reads from config
- [x] `resolve_course()`, `resolve_assess_defaults()`, `resolve_anonymize()`
  helpers in `cli/_config_defaults.py`
- [x] `assess setup` options read defaults from config files
- [x] `grading submissions`/`grading show` read `anonymize` from config

### In Progress

- v0.1.20 on `fix/legacy-skills`: 606 unit tests passing; `tests/integration/test_assess_workflow.py` passed in sandbox `23788` on 2027-01-02, including a real test grade that a second submit left unchanged (content deleted). The live run exposed a gap the unit tests missed: a rubric not used for grading leaves no score, so existing rubric assessments now count as graded too

### Planned

- Keep announcements under `dauber discussions`; Canvas represents an
  announcement as a discussion topic. Reconsider a separate CLI alias only
  after migration use establishes need.
- Validate assignment-date ordering for dates provided in one operation;
  Canvas remains final authority for date-window policy.
- Add `dauber quizzes` (Classic Quiz reports) without new core-layer changes:
  reuse `CanvasClient.get_paginated()`, bracket-notation `form_data`, and
  `CanvasClient.download()`.
- Quiz-report skill is S9 `canvas-quiz-reports` in batch 3 (v0.2.0); see
  `specs/dauber-pi-skills-spec.md`.
- Credential command (v0.1.17): keep `CANVAS_API_KEY` env as first source;
  fall back to `canvas_api_key_command` in global config (e.g. `pass show
  API/CANVAS_API_KEY`). Design in `specs/dauber-pi-skills-spec.md`.
- Pi skills batch 2 (v0.1.17) and batch 3 (v0.2.0) per the skills spec.
- Do not overload omitted update date options as clears. Use explicit clear
  flags that send `null` to Canvas.

### Deferred or Cut

- Student commands (deferred -- not needed for instructor workflows)

## Technical Debt

### Known Debt

- Legacy skills (assess-*, course-overview, grading-overview, rubrics-create)
  work again since v0.1.20 but keep their old design; batch 3 `canvas-*` skills
  replace them.
- Skill helper scripts tested in CI via `tests/skills/` (stub `dauber`); add a
  test module for each new skill script.
- Legacy skills drifted from CLI syntax; repaired in v0.1.20.
  The duplicate Claude/Pi copies were resolved in v0.1.19; CI validation of
  embedded `dauber` commands arrived in v0.1.20.

### Recently Resolved

- `EaselContext` renamed to `DauberContext` after the v0.1.8 package rename.
- --test callback used two separate asyncio.run() calls; httpx client
  bound to first event loop caused crash on cleanup. Fixed by combining
  test + close into single async function.

## Dependency Status

### External Dependencies

- **httpx:** async HTTP client for Canvas API
- **typer:** CLI framework with rich integration
- **pydantic / pydantic-settings:** config and data validation
- **rich:** terminal output formatting (tables, panels)
- **tomli-w:** TOML write for config files (stdlib tomllib for reads)
- **ruff:** linting and formatting (dev dependency)
- **pytest / pytest-asyncio:** testing (dev dependency)

### Pending Updates

(none -- dependencies not yet pinned)

## Challenges and Blockers

### Current Blockers

(none)

### Resolved Challenges

- httpx mock transport for client tests: used custom
  `AsyncBaseTransport` subclass instead of `respx` library
- Pagination test hung because URL string matching was fragile;
  switched to parsing `request.url.params` dict directly
- Integration tests appeared to skip for missing API credentials when only the
  sandbox course id was wrong: the skip reason was a static string listing all
  requirements. Fixed by rendering the reason from the missing-variable list,
  plus a `CANVAS_SANDBOX_ID` typo hint

### Lessons Learned

- Check that a safety promise in a skill is enforced in code; fixing only the
  broken syntax would have made an unguarded grade overwrite reachable
- A skill being listed by a harness does not mean it works: v0.1.19 passed
  discovery with 7 skills whose commands the CLI rejects
- Run the suite with `GITHUB_ACTIONS=true` before pushing; CI forces color, which
  breaks tests that match raw help output
- Test packaging from a built wheel, not the repo: `commands install` worked
  in every dev checkout and failed for every PyPI user since v0.1.8
- Agent shells are fresh per call: credentials must be sourced in the same
  command as `dauber`; interactive prompts do not work, so guards must be flags

- Mock httpx at transport level, not with monkeypatching -- cleaner
  and tests actual request construction
- Parse URL params from the request object, not string matching
- For CLI tests, mock at the service function level and patch
  get_context to avoid needing real config/credentials
- AsyncMock works well for service functions called from
  async_command-bridged CLI commands
- Probe live Canvas endpoints before coding against them: the quiz-report API
  differs from documented assumptions (bare arrays, `file` rather than
  `attachment`, no `workflow_state` on the report object)
- Static skip reasons hide the real cause; render them from actual state and
  run pytest with `-rs`

## Next Steps

### Immediate Actions (Next Session)

v0.1.19 shipped; v0.1.20 ready for release, then v0.2.0 starting with `canvas-snapshot`. Skill spec: `specs/dauber-pi-skills-spec.md` (batch 3, open decisions).

- [x] v0.1.16 released (PR #10, tag `v0.1.16`, PyPI 2026-12-03); global skills installed from PyPI; spa282 local `canvas-announcements` copy removed (staged in spa282, not committed)
- [x] Credential command: `core/credentials.py`, 19 new tests, clean missing-credential error; verified live with `pass`
- [x] Base-URL default removed (decided 2026-12-03: error, no fallback)
- [x] `dauber` skill credentials section and `context.py` key-source report
- [x] Global config has `canvas_base_url` + `canvas_api_key_command` (added by user via `config init` prompts)
- [x] Announcement operations: `--message-file`, `message_html`, `--delayed-post-at` / `--lock-at` / clears, richer projections; draft-publish quirk fixed; 6 sandbox integration tests pass in `23788`
- [x] `config show --format json`; table output renders `[...]` literally
- [x] `canvas-announcements` helper → `--message-file` + `--post-at` / `--lock-at`; live scheduled post verified hidden from students, then deleted
- [x] CI tests for skill helper scripts: `tests/skills/` (stub `dauber` + `pandoc` on PATH, 13 tests); CI lints `.pi/skills/`
- [x] Batch 2: `canvas-course-setup` (+ `config init --no-input --set`; enrollments list all roles and the test student)
- [x] Batch 2: `canvas-pages` (+ `pages --body-file`, `body_html`; delete commands honour `--format json`)
- [x] Batch 2: `canvas-assignments` (+ description/group/types flags, `assignments groups`; **fixed `rubrics attach`, which never attached**)
- [x] Batch 2: `canvas-gradebook-sync` (plan-id approval, drift/decrease/unpublished guards; grading unpublished assignments fails with 401 in Canvas)
- [x] v0.1.17 released: CHANGELOG section, version bump, wheel smoke test, PR #11 merged, tag `v0.1.17`, PyPI publish; global skills refreshed
- [x] spa282: project copies of dauber skills removed (`10ca953`, local commit, not pushed)
- [ ] Push spa282 (user's call)
- [ ] First real scheduled announcement in spa282 (live use of `--post-at`)
- [x] Audit log location decided (user, 2026-12-03) and shipped as v0.1.18: `dauber/logs/`
- [x] Claude adapters decided (2026-12-06): repo-local `.agents/skills/` + per-skill `.claude/skills/` symlinks; ships in v0.1.19
- [x] v0.1.19: move skills to `.agents/skills/`; `dauber skills install/status`; stale check; deprecate `commands install`; verify in Pi and Claude Code
- [x] v0.1.19 release: PR #14 merged, tag `v0.1.19`, release CI green, on PyPI
- [x] v0.1.20 approved and implemented
- [ ] v0.1.20 release: merge, tag, GitHub release, confirm PyPI
- [ ] Close issue #9 if confirmed done (file path for `grading submit-rubric` shipped in v0.1.5; issue still open)

### Medium-term Goals (Next Few Sessions)

- v0.2.0: batch 3 skills (S2 `canvas-assess` last – grades), S4 `canvas-snapshot`, S5 `canvas-dates`, S6 `canvas-rubrics`, S9 `canvas-quiz-reports`; remove remaining legacy skills (`assess-*`, `course-overview`, `grading-overview`, `rubrics-create`).
- Complete v0.2.0 skill audit and canonical-source design.
- Consider coverage threshold after one more baseline release.

### Decisions Needed

- Resolved 2026-12-06: skills install into the course repo only (`.agents/skills/`, Claude symlinks on request); committing them is the user's call; install redesign ships as v0.1.19.
- Resolved 2026-12-03: audit logs go in one `dauber/logs/` per course repo (shipped v0.1.18).
- Resolved 2026-12-03: release mapping – v0.1.16 = packaging fix + batch 1; announcement ops + credential command → v0.1.17; batch 2 → v0.1.18; revised same day: batch 2 folded into v0.1.17.
- Resolved 2026-12-03: `discussions show` gains a `message_html` field (not a `--raw` flag).
- Resolved 2026-12-03: credentials stay env-first, with a configurable command fallback (`pass`).
- Resolved 2026-12-03: no default Canvas host; missing base URL is an error.
- Resolved 2026-12-03: which skills survive – superseded by the skill catalog in `specs/dauber-pi-skills-spec.md`.

## Release Planning

### Next Release

v0.1.20 – legacy skill repair, grade-overwrite guard, CI command check.

Then v0.2.0: agent skill reset – batch 3 skills and legacy removal.

### Release History

| Version | Date       | Key Changes                                              |
|---------|------------|----------------------------------------------------------|
| 0.1.19  | 2027-01-02 | Repo-local skill install (`.agents/skills/`, manifest, stale check, Claude links); `.claude/commands/` retired |
| 0.1.18  | 2026-12-03 | Audit logs in `dauber/logs/` (path-keyed, gradebook gitignored), legacy log import |
| 0.1.17  | 2026-12-03 | Credential command (`pass`), no default host (breaking), announcement scheduling, Pi skills batch 2, `rubrics attach` fix |
| 0.1.16  | 2026-12-03 | Agent skills bundled in wheel (`commands install` fix); Pi skills `dauber` + `canvas-announcements` |
| 0.1.15  | 2026-09-18 | CI assertion and JSON-output fixes; carries v0.1.14 features to PyPI |
| 0.1.14  | 2026-09-17 | Assignment availability windows; Classic Quiz report export; tagged, not published to PyPI (CI failed) |
| 0.1.13  | 2026-08-20 | Assignment-group metadata in list/show                    |
| 0.1.12  | 2026-08-20 | ExternalUrl module-item CRUD, bracket-notation form encoding |
| 0.1.11  | 2026-08-19 | Initial ExternalUrl CRUD (off-main side commit, superseded) |
| 0.1.10  | 2026-08-19 | Pyright + CI, module-item validation fixes, sandbox CRUD (tagged, not published to PyPI) |
| 0.1.9   | 2026-05-11 | Coverage baseline and module-item CRUD                   |
| 0.1.8   | 2026-04-06 | Rename to dauber, PyPI publish, CI, PDF/unicode fixes    |
| 0.1.7   | 2026-03-24 | Pi Agent Skills: --pi flag, .pi/skills/, 294 tests  *    |
| 0.1.6   | 2026-03-24 | Rubrics sub-app, DOCX/PDF extraction, commands fix; 288 tests * |
| 0.1.5   | 2026-03-18 | CSV output format (#8), file-based rubric grading (#9)   |
| 0.1.4   | 2026-02-25 | Course changed to --course/-c option (fix #6)            |
| 0.1.3   | 2026-02-25 | Config-driven defaults, optional course arg              |
| 0.1.2   | 2026-02-25 | XDG config, TOML local config, --defaults flag           |
| 0.1.1   | 2026-02-25 | --anonymize flag, expanded skill commands                |
| 0.1.0   | 2026-02-23 | Initial release (all core phases)                        |

* 0.1.6/0.1.7 were internal milestone labels — never git-tagged nor
  published to PyPI; their work shipped in 0.1.8 (first PyPI release).
   v0.1.10 was git-tagged but never published to PyPI (carried upstream
  by 0.1.11).
