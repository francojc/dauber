# Changelog

All notable changes to dauber are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.1.20] - 2027-01-02

Repairs the seven older skills and stops `assess submit` from overwriting grades.

### Fixed

- **`assess submit --confirm` overwrote existing Canvas grades.** The documented protection was never implemented, and a second run reposted grades and comments. Students who already have a grade or rubric assessment in Canvas are now skipped, including those who resubmitted after grading. A rerun after a partial failure retries only the students who were not graded.
- `assess submit` refuses a file that was built for a different course or assignment.
- The `assess-*`, `course-overview`, `grading-overview`, and `rubrics-create` skills used command syntax dauber rejects, so none of them could run. They now use valid commands, no longer refer to retired slash commands, and no longer promise behaviour dauber does not have.
- README examples that put `--format` after the subcommand.

### Added

- `assess submit --overwrite-graded` replaces existing grades on purpose.
- `assess submit` warns when Canvas saves the rubric but records no grade (the assignment's rubric is not used for grading).
- Every `dauber` command written in a skill or the README is checked against the CLI in the test suite.

### Changed

- The `assess submit` dry run reads current Canvas grades (so it needs credentials), lists who would be graded and who is skipped, and supports `--format json`.
- `assess setup` writes to `dauber/assessments/` instead of `.claude/assessments/` and adds a `.gitignore` there, because the files contain student work. Existing files stay where they are and still work.
- The `assess-refine` skill no longer marks assessments as approved by default; approval is the instructor's.

## [0.1.19] - 2027-01-01

Skills install into the course repo, with upgrade tracking.

### Added

- `dauber skills install [--claude] [--force] [--dry-run] [--dir PATH]` installs the bundled skills into the course repo's `.agents/skills/` (read by Pi and Codex); never into your home folder. The project root is the nearest folder with `dauber/config.toml`, else the git root. `--claude` adds per-skill relative symlinks in `.claude/skills/`; once added, upgrades keep them.
- Install manifest `.agents/skills/.dauber-skills.json` (dauber version + per-skill hash), and `metadata.dauber-version` stamped into each installed `SKILL.md`. Reinstalls replace unchanged skills, remove skills a release dropped, leave your own skills alone, and refuse to overwrite skills you edited unless `--force`.
- `dauber skills status` (supports `--format json`) compares the installed skills with this dauber and lists leftover dauber skills in `./.pi/skills/`, `~/.pi/agent/skills/`, and `~/.claude/skills/`.
- Stale-skill notice: every dauber command prints one line to stderr when the repo's skills come from an older or newer dauber, or when old dauber skills in `./.pi/skills/` would shadow them in Pi. stdout (and `--format json`) is untouched. Skipped for `skills`, `config`, `commands`, and `--help`; turn off with `DAUBER_NO_SKILL_CHECK=1` or `skill_check = false` in global or local config.
- The `dauber` skill's `context.py` reports the installed skills version against the dauber on PATH and warns on a mismatch.

### Deprecated

- `dauber commands install` is hidden and will be removed in v0.2.0. `--pi` runs `dauber skills install` (`--overwrite` maps to `--force`). The other forms (`--global`, Claude commands by default or `--local`) exit 1 with a pointer to `skills install`; dauber no longer writes skills into your home folder.

### Removed

- `.claude/commands/` (11 legacy slash commands) is no longer shipped. Claude Code reads the same skills through `dauber skills install --claude`. Delete old copies from `~/.claude/commands/` (`assess/`, `assignments/`, `content/`, `course/`, `discuss/`, `grading/`, `rubrics/`).

### Fixed

- `dauber config init` and `config global` no longer drop config keys they do not prompt for (such as `skill_check`) when rewriting the file.

### Changed

- Agent skills moved from `.pi/skills/` to `.agents/skills/`, the Agent Skills standard location read by Pi and Codex; this is now the single source for every harness. The wheel bundles them at `dauber/_bundled/skills`. The `dauber` skill no longer mentions a Pi-specific path.

## [0.1.18] - 2026-12-03

Audit logs move to one folder per course repo.

### Changed

- Skill audit logs now live in `dauber/logs/` in the project root (the directory holding `dauber/config.toml`): `announcements.jsonl`, `pages.jsonl`, `assignments.jsonl`, `setup.jsonl`, and `gradebook/sync-<time>.jsonl`. Records are keyed by the source file's path relative to the project root, so same-named files in different folders no longer collide (`canvas-pages` and `canvas-assignments` used to match on file name only).
- `canvas-course-setup` adds `dauber/logs/gradebook/` to `.gitignore` (grades per Canvas user ID are student records) and leaves the other logs committable. A pre-0.1.18 `dauber/setup-log.jsonl` is moved to `dauber/logs/setup.jsonl`.
- Gradebook sync logs are no longer written next to the CSV.

### Added

- Legacy logs written next to source files by 0.1.17 (`.canvas-announcements.jsonl`, `.canvas-pages.jsonl`, `.canvas-assignments.jsonl`) are read automatically and copied into the new log, once, on the first write. Previews never write. The old files are left in place and can be deleted.
- `dauber` skill preflight (`context.py`) reports the logs folder and warns when `dauber/logs/gradebook/` exists but is not gitignored.

## [0.1.17] - 2026-12-03

Adds credential lookup via a configurable command (e.g. `pass`) and announcement scheduling, and ships Pi skills batch 2. **Breaking:** there is no default Canvas host; set `CANVAS_BASE_URL` or `canvas_base_url`.

### Added

- Credential command: when `CANVAS_API_KEY` is unset, dauber runs `canvas_api_key_command` from the global config (or `CANVAS_API_KEY_COMMAND`), e.g. `pass show API/CANVAS_API_KEY`, and uses the first output line. Runs without a shell, with a timeout, only when a command needs Canvas.
- `discussions create|update --message-file FILE`: read the HTML body from a UTF-8 file.
- `discussions create|update --delayed-post-at ISO` and `--lock-at ISO`; `update` adds `--clear-delayed-post-at` and `--clear-lock-at`. ISO 8601 and ordering validated.
- `discussions show` adds `message_html` (raw body). List, show, create, and update output include `delayed_post_at`, `lock_at`, `pinned`, and `html_url`.
- `config show --format json` prints `{key: {value, source}}`.
- `pages create|update --body-file FILE`; `pages show` adds `body_html`; page list/show/create/update output includes `page_id` and `html_url`.
- Pi skill `canvas-pages` (replaces `content-publish`): idempotent page publishing keyed by `page_id` in `.canvas-pages.jsonl`, text-diff preview, refusal to duplicate same-title pages (`--adopt SLUG`), unpublished by default, optional one-time module placement.
- `assignments create|update --description HTML | --description-file FILE` and `--group ID` (validated: Canvas silently ignores unknown group IDs); `update --types`; new `assignments groups`. `assignments show` adds `description_html` and `html_url`; create/update output includes `assignment_group_id` and `html_url`.
- Pi skill `canvas-assignments` (replaces `assignments-create`): Markdown + TOML front matter → idempotent create/update keyed by assignment ID, field-by-field change preview, group lookup by name, rubric attach, rubric/points mismatch warning.
- Pi skill `canvas-gradebook-sync`: external CSV + TOML column map → email-joined grade plan (complete/points rules, blank policy) → apply only the approved plan id; refuses on drift, holds grade decreases, blocks unpublished assignments; PII-free JSONL audit log.
- `courses enrollments` adds `roles` (every enrollment per user), `is_student`, and `is_test_student`, and includes the Student View test student. The table shows `roles`.
- `canvas_base_url` in the global config, used when `CANVAS_BASE_URL` is unset. `config global` prompts for both keys; `config init` asks for whichever is missing and saves it to the global config.
- `config init --no-input --set KEY=VALUE`: write local config without prompts (for scripts and agents); rejects unknown and global-only keys.
- Pi skill `canvas-course-setup` (replaces `course-setup`): course lookup, dry-run plan, guarded apply (`--confirm WRITE`) via `config init --no-input`, `.gitignore` hardening for student data, and a stale-link report for `_variables.yaml`.
- CI lints `.pi/skills/` and tests skill helper scripts with a stub `dauber` (`tests/skills/`).

### Changed

- **Breaking:** no default Canvas host. Without `CANVAS_BASE_URL` or `canvas_base_url`, dauber stops with an error instead of calling `canvas.illinois.edu`.
- Credential keys in a local `dauber/config.toml` are ignored with a warning.
- `dauber` Pi skill: preflight reports credential sources; `_env.sh` is now a fallback.
- `canvas-announcements` skill: bodies go through `--message-file`; `--post-at` (ISO with offset or `filename@HH:MM`) and `--lock-at` schedule the announcement; the audit log records `post_at`, `lock_at`, `html_url`. Requires dauber 0.1.17.

### Removed

- Pi skill `assignments-create`, replaced by `canvas-assignments`.
- Pi skill `content-publish`, replaced by `canvas-pages`.
- Pi skill `course-setup`, replaced by `canvas-course-setup`. Legacy Pi skills now point to it instead of the Claude-only `/course:setup`.

### Fixed

- Missing credentials print a one-line error and exit 1 instead of a traceback.
- `discussions update` date edits no longer publish drafts: Canvas publishes a draft topic when `lock_at` is set or cleared or `delayed_post_at` is cleared without `published` (verified live). dauber now resends the current state.
- **`rubrics attach` did not attach.** It sent `PUT /rubrics/:id` with a JSON body, which Canvas answered with 200 but ignored. It now posts form data to `/rubric_associations` and fails unless Canvas confirms the association (verified live).
- `pages delete`, `modules delete`, and `modules items delete` honour `--format json`.
- Table and plain output render square brackets literally; titles such as `[dauber-test]` or `[Title Here]` were swallowed as Rich markup.
- Integration test `test_module_external_url.py` wrote to Canvas without `CANVAS_SANDBOX_WRITE_ENABLED=1`; all writing tests now share the gate.

## [0.1.16] - 2026-12-03

### Added

- Pi skill `dauber`: shared conventions for Canvas work (config/credential preflight via `scripts/context.py`, read/write command map, JSON-to-file handling, Markdown-to-HTML, FERPA, preview → approval → confirm write protocol).
- Pi skill `canvas-announcements`: dated Markdown announcements → Pandoc HTML → preview → guarded publish (`--confirm PUBLISH`), with local and remote duplicate detection and a JSONL audit log. Course defaults come from `dauber/config.toml`.

### Changed

- `commands install --pi` copies whole skill directories (scripts, references) and discovers skills from the source tree instead of a hard-coded list.

### Removed

- Pi skill `discuss-announce`, replaced by `canvas-announcements`. The Claude Code `/discuss:announce` command is unchanged.

### Fixed

- `commands install` failed on wheel installs (`Source not found: …/.pi/skills/assess-setup/SKILL.md`) because agent files were not packaged. The wheel now bundles them under `dauber/_bundled/`.

## [0.1.15] - 2026-09-18

Includes assignment availability windows and Classic Quiz report exports from v0.1.14, whose GitHub release failed CI and did not publish to PyPI.

### Fixed

- Strip ANSI styling before asserting assignment validation messages in CLI tests, fixing failures in CI on Python 3.11 and 3.12.
- Write JSON output without Rich rendering so forced color cannot inject ANSI codes or alter literal content; add regression coverage.

## [0.1.14] - 2026-09-16

### Added

- Assignment availability windows: `--unlock-at` and `--lock-at` for create and update, plus projections in list, show, create, and update output
- Explicit `assignments update` clear flags: `--clear-unlock-at`, `--clear-due-at`, and `--clear-lock-at`
- ISO 8601 date validation, supplied-date ordering checks, and opt-in Canvas sandbox coverage for availability windows
- `dauber quizzes` sub-app: Classic Quiz discovery (`list`, `show`, `resolve-assignment`) and report lifecycle (`reports list|create|show|download`)
- Quiz report export with asynchronous generation polling, `--regenerate` to force a new report, safe output (no overwrite without `--force`, atomic write, byte-preserving CSV), and stderr progress so JSON/CSV output stays clean
- `scripts/probe_quiz_reports.py` for inspecting live quiz-report API responses

## [0.1.13] - 2026-08-20

### Added

- Assignment list and show output now includes Canvas assignment-group ID, name, and weight

## [0.1.12] - 2026-08-20

### Added

- Guarded live Canvas sandbox coverage for ExternalUrl module-item create, show, list, update, and delete operations

### Fixed

- Module-item create and update requests now use Canvas bracket-notation form encoding instead of JSON
- ExternalUrl creation maps CLI `--url` to Canvas `external_url`
- Module-item creation with `--publish` now publishes through Canvas's update endpoint, which is required because its create endpoint ignores `published`

## [0.1.11] - 2026-08-19

### Added

- Initial ExternalUrl module-item CRUD support, released to PyPI

### Note

- This release was tagged on a side commit (5b0d0d6), not on main. Its
  work was subsequently reworked and released as v0.1.12 on main (which
  renamed the integration test to `test_module_items.py` and expanded the
  implementation). Tag kept for PyPI release integrity.

## [0.1.10] - 2026-08-19

### Added

- `pyright` to development dependencies and CI type-checking

### Fixed

- Module-item creation validation now emits consistent error messages and exit code 2 across supported Typer/Click versions
- Page, assignment, discussion, and course-page HTML stripping accepts missing Canvas body fields

### Verified

- Live Canvas sandbox module-item CRUD: create, show, list, update, and delete a temporary `SubHeader` item; cleanup deleted temporary module

## [0.1.9] - 2026-05-11

### Added

- Coverage configuration and `just cov` recipe using `pytest-cov`; CI now runs
  a coverage report without enforcing a threshold
- `dauber modules items` subcommands for module item CRUD:
  `list`, `show`, `create`, `update`, and `delete`
- Module item service functions for Canvas `Page`, `Assignment`, `Discussion`,
  `File`, `ExternalUrl`, and `SubHeader` items
- Read-only Canvas sandbox integration-test scaffold under `tests/integration/`

### Changed

- Renamed internal `EaselContext` class to `DauberContext` in
  `cli/_context.py` and `cli/app.py` — missed in the v0.1.8 package rename
- README documents module item commands, coverage, and integration-test usage

### Fixed

- `.coverage`, `coverage.xml`, and `htmlcov/` are ignored; tracked coverage
  artifact removed from source control

## [0.1.8] - 2026-04-06

### Changed

- **Package renamed from `easel` to `dauber`** — all internal imports,
  entry points, config paths (`dauber/config.toml`,
  `~/.config/dauber/config.toml`), and documentation updated accordingly
- First public release published to [PyPI](https://pypi.org/project/dauber/)
- `pyproject.toml` expanded with `description`, `license`, `authors`,
  `keywords`, `classifiers`, and `[project.urls]` for PyPI metadata
- README updated with CI, PyPI version, Python version, and license badges

### Added

- `LICENSE` (MIT, 2025, Jerid Francom)
- `justfile` with recipes covering setup, dev, code quality, testing,
  build/release, Nix, and utility workflows
- `.github/workflows/ci.yml`: lint, type-check, test (Python 3.11 + 3.12),
  build, and trusted-publisher PyPI publish on release

### Fixed

- PDF text extraction now collapses inter-word newlines into spaces via
  `_normalize_extracted_text()`. `pypdf` emits a newline at every glyph
  boundary in positional PDF layouts, producing fragmented
  `\nword\n \nword\n` output; the normalizer folds single-newline runs
  into a single space while preserving real paragraph breaks (double
  newlines)
- Assessment JSON files now written with `ensure_ascii=False` so accented
  and non-Latin characters (e.g. `í`, `é`, `ñ`) are stored as literal
  UTF-8 rather than `\uXXXX` escape sequences

## [0.1.7] - 2026-03-24

### Note

Internal milestone label — never git-tagged nor published to PyPI as a
discrete release. Work shipped in v0.1.8 (the first PyPI release).

### Added

- `.pi/skills/` directory with 11 pre-converted Pi Agent Skills (`SKILL.md`)
  covering all existing Claude Code skill commands: `assess-setup`,
  `assess-ai-pass`, `assess-refine`, `assess-submit`, `assignments-create`,
  `content-publish`, `course-overview`, `course-setup`, `discuss-announce`,
  `grading-overview`, `rubrics-create`
- `dauber commands install --pi` installs Pi skills to `./.pi/skills/` (local)
- `dauber commands install --pi --global` installs to `~/.pi/agent/skills/`
- `--global` flag on `commands install` (Pi-only; raises error without `--pi`)
- Mutual-exclusion guard: `--pi` and `--local` raise an error (different
  harnesses and different directory conventions)
- 6 new tests in `tests/cli/test_commands.py`; 294 total

### Changed

- `commands install` help text updated: "Install agent skill commands
  (Claude Code or Pi)."
- Claude install logic refactored into `_install_claude_commands()` for
  symmetry with new `_install_pi_skills()`

## [0.1.6] - 2026-03-24

### Note

Internal milestone label — never git-tagged nor published to PyPI as a
discrete release. Work shipped in v0.1.8 (the first PyPI release).

### Added

- `dauber rubrics` sub-app with five commands: `list`, `show <id>`,
  `create --file <path>`, `import --csv <path>`, `attach <rubric_id> <assignment_id>`
- `create_rubric` service: validates criteria schema before any network
  call, encodes bracket-notation form-data, raises `CanvasError` on HTTP
  errors
- `parse_rubric_csv` service: parses Canvas wide-format CSV template into
  `(title, criteria)` using positional column slicing; handles variable-length
  rating triplets, validates rubric name uniqueness and numeric points
- `attach_rubric` service: `PUT /courses/:id/rubrics/:rubric_id` with
  `rubric_association` body; optional `use_for_grading` flag
- `.claude/commands/rubrics/create.md` skill: guided end-to-end workflow
  (CSV / JSON / interactive), captures rubric ID, offers attachment,
  suggests `/assess:setup` as next step
- DOCX and PDF attachment text extraction in the assessment service:
  `_extract_docx_text()`, `_extract_pdf_text()`, `_extract_attachment_text()`;
  submission fetch now includes `attachments` in Canvas API params so
  file-upload submissions are included in assessment JSON
- `python-docx` and `pypdf` added as runtime dependencies
- 18 new tests (7 service + 5 CLI + 6 assessment attachment); 288 total

### Changed

- `assignments rubrics` and `assignments rubric` commands removed from
  `dauber assignments`; all rubric commands now live under `dauber rubrics`
- `assignments/create.md` Step 5 simplified: inline JSON example and
  Option A/B branching replaced with a one-line handoff to `/rubrics:create`

### Fixed

- `rubrics` command group missing from `_COMMAND_GROUPS` in
  `cli/commands.py`; `dauber commands install` now copies
  `rubrics/create.md` to the target commands directory

## [0.1.5] - 2026-02-25

### Added

- `--format csv` output mode: writes header row + data rows via
  `csv.writer` to stdout. Pipe-friendly (no Rich markup). Works on
  all commands that support table output (Issue #8)

### Changed

- `grading submit-rubric` now accepts a file path to a JSON file
  instead of an inline JSON string. Errors on missing file or
  invalid JSON with clear messages (Issue #9)

## [0.1.4] - 2026-02-25

### Fixed

- `course` changed from positional argument to `--course`/`-c` option
  across all 29 commands in 7 CLI modules. Fixes greedy positional
  parsing where `dauber assignments rubric 660168` consumed `660168`
  as the course instead of `assignment_id` (Issue #6)

## [0.1.3] - 2026-02-25

### Added

- Config-driven defaults: commands read `canvas_course_id` from
  `dauber/config.toml` when the course argument is omitted
- `resolve_course()` helper falls back to local then global config
- `assess setup` options (`--level`, `--feedback-language`,
  `--language-learning`, `--language-level`, `--formality`,
  `--anonymize`, `--course-name`) now read defaults from config
- `grading submissions` and `grading show` read `anonymize` from config
  when the flag is not explicitly passed

### Changed

- `course` argument is now optional on all commands that accept it
  (25 commands across 7 CLI modules)
- `--anonymize` on grading commands changed from simple flag to
  `--anonymize/--no-anonymize` to support config override

## [0.1.2] - 2026-02-25

### Added

- XDG-compliant global config: respects `$XDG_CONFIG_HOME`
  (default `~/.config/dauber/config.toml`)
- `--defaults` flag on `dauber config global` for non-interactive setup
- `--local` flag on `dauber commands install` to install skill commands
  into the current repo's `.claude/commands/` instead of globally
- `dauber commands install` now covers all 6 command groups (assess,
  assignments, content, course, discuss, grading)

### Changed

- Local config moved from `.claude/course_parameters.yaml` (YAML)
  to `./dauber/config.toml` (TOML)
- Improved `--help` text across all sub-apps and commands
- README rewritten as a user-facing document with standard structure

### Removed

- `pyyaml` dependency (all config is now TOML)

## [0.1.1] - 2026-02-25

### Added

- `--anonymize` flag for FERPA-compliant PII stripping on
  `assess setup`, `grading submissions`, and `grading show`
- `anonymize` field in local course config
- Claude Code skill commands for assignments, content, course,
  discuss, and grading groups

### Changed

- `assess:setup` and `course:setup` skill commands read `anonymize`
  from course config

### Fixed

- Removed deprecated `.direnv/bin/nix-direnv-reload` script

## [0.1.0] - 2026-02-23

Initial release. Full Canvas LMS CLI for instructor workflows.

### Added

- **Core layer:** `CanvasClient` (httpx async, pagination, 429 retry),
  `Config` (pydantic-settings), `CourseCache` (bidirectional code/ID
  mapping)
- **Courses:** `list`, `show`, `enrollments`
- **Assignments:** `list`, `show`, `create`, `update`, `rubrics`,
  `rubric`
- **Grading:** `submissions`, `show`, `submit`, `submit-rubric`
- **Assessment workflow:** `setup`, `load`, `update`, `submit`
  (dry-run by default, `--confirm` to post)
- **Modules:** `list`, `show`, `create`, `update`, `delete`
- **Pages:** `list`, `show`, `create`, `update`, `delete`
  (slug-based identification)
- **Discussions:** `list`, `show`, `create`, `update`
  (with announcement support)
- **Config sub-app:** `init`, `global`, `show` with YAML/TOML
  file management and global-to-local inheritance
- **Commands sub-app:** `install` to copy assess skill commands
  to `~/.claude/commands/`
- Three output formats: `table`, `json`, `plain`
- Shell completion via `--install-completion`
- `--test` flag for Canvas API connectivity check
- 234 tests passing across services and CLI layers

[0.1.20]: https://github.com/francojc/dauber/compare/v0.1.19...v0.1.20
[0.1.19]: https://github.com/francojc/dauber/compare/v0.1.18...v0.1.19
[0.1.18]: https://github.com/francojc/dauber/compare/v0.1.17...v0.1.18
[0.1.17]: https://github.com/francojc/dauber/compare/v0.1.16...v0.1.17
[0.1.16]: https://github.com/francojc/dauber/compare/v0.1.15...v0.1.16
[0.1.15]: https://github.com/francojc/dauber/compare/v0.1.14...v0.1.15
[0.1.14]: https://github.com/francojc/dauber/compare/v0.1.13...v0.1.14
[0.1.13]: https://github.com/francojc/dauber/compare/v0.1.12...v0.1.13
[0.1.12]: https://github.com/francojc/dauber/compare/v0.1.11...v0.1.12
[0.1.11]: https://github.com/francojc/dauber/compare/v0.1.10...v0.1.11
[0.1.10]: https://github.com/francojc/dauber/compare/v0.1.9...v0.1.10
[0.1.9]: https://github.com/francojc/dauber/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/francojc/dauber/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/francojc/dauber/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/francojc/dauber/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/francojc/dauber/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/francojc/dauber/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/francojc/dauber/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/francojc/dauber/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/francojc/dauber/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/francojc/dauber/releases/tag/v0.1.0
