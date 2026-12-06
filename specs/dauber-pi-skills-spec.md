# Dauber Pi skills

## Purpose

Ship a small, coherent set of Pi Agent Skills that make Canvas work through `dauber` safe and reproducible. Skills encode workflows that need judgment or several coordinated commands. The CLI stays the product API; skills are adapters.

Origin: brainstorm on 2026-12-03 from real course use in `~/Projects/github/francojc/spa282` (SPA 282, Fall 2026, Canvas course `83356`). That repo had already grown project-local scripts and one skill that worked better than the bundled skills. This spec generalizes those patterns.

## Problems found (2026-12-03)

1. **Install broken from PyPI.** `dauber commands install --pi` on 0.1.15 failed with `Source not found: …/python3.14/.pi/skills/assess-setup/SKILL.md`. The wheel only packaged `src/dauber`. `.pi/skills/` and `.claude/commands/` existed only in a source checkout. The Claude path had the same latent bug.
2. **Bundled Pi skills are stale copies of the Claude commands.** They point to `.claude/assessments/…`, `/course:setup`, and positional course arguments, and lack consistent safety gates.
3. **Installer copied only `SKILL.md`.** Skills could not bundle helper scripts or references.
4. **No shared conventions.** Each skill restated (or omitted) config, credential, and write-safety rules.

## Design decisions

| Decision | Choice |
|---|---|
| Home | dauber repo, `.agents/skills/` (was `.pi/skills/` until v0.1.18); installed per course repo with `dauber skills install [--claude]` (v0.1.19) |
| Granularity | Hybrid: one core skill (`dauber`) plus focused workflow skills that reference it |
| Language | Skill text in English; student-facing output in `feedback_language` from config |
| Safety | Every Canvas write follows preview → explicit user approval → guarded execute (`--confirm …`) → report + audit log |
| Reproducibility | Write workflows ship a helper script with dry-run as the default. Versioned source files drive Canvas content. |
| Course specifics | Stay in each course repo (`AGENTS.md`, READMEs, local `.pi/`). Global skills read `dauber/config.toml`; no hard-coded course codes. |
| Naming | `dauber` for core; `canvas-<workflow>` for workflow skills |

## Shared conventions (implemented in the `dauber` core skill)

- **Preflight:** `scripts/context.py` merges local `./dauber/config.toml` (found by walking up) over the global config. It reports credential *presence* only, `_env.sh` helpers found in the project, and missing tools (`--require pandoc`). It never calls Canvas. Exit 1 on hard problems.
- **Credentials:** env only (`CANVAS_API_KEY`, `CANVAS_BASE_URL`). Each agent bash call is a fresh shell, so `source _env.sh` must run in the same command as `dauber`. Never print the token, and never go looking in `pass`/keychains unprompted. An unset `CANVAS_BASE_URL` blocks writes (it would silently hit the default host).
- **Reads:** `dauber --format json …` saved to a file, then parsed. No `dauber … | python3`: tirith blocks pipe-to-interpreter, and files are reproducible.
- **Content:** Canvas bodies are HTML. Convert Markdown with `pandoc --from=gfm --to=html5 --wrap=none`. No Pandoc → stop. Never send raw Markdown.
- **Dates:** ISO 8601 with offset; echo local time in previews.
- **FERPA:** `--anonymize` by default. Keep student data out of git (check `.gitignore`). No student work to external services.
- **Command map:** `references/commands.md` classifies every command as R / W / W! (destructive or student-visible) / L (local).

## Skill catalog and roadmap

IDs are stable references for planning. Legacy skills are listed where a new skill replaces them.

| ID | Skill | Purpose | Port from (spa282 unless noted) | Replaces legacy | Batch | Status |
|---|---|---|---|---|---|---|
| S0 | `dauber` | Core conventions, preflight, command map | – | – | 1 | Released v0.1.16 |
| S1 | `canvas-announcements` | Dated Markdown → HTML → preview → guarded publish; duplicate checks; JSONL audit log | `.pi/skills/canvas-announcements/` | `discuss-announce` (removed) | 1 | Released v0.1.16 |
| S3 | `canvas-pages` | Markdown/HTML → create once, then update in place (log keyed by `page_id`) → text-diff preview → optional module placement | – | `content-publish` (removed) | 2 | Released v0.1.17 |
| S7 | `canvas-gradebook-sync` | External CSV joined by email → TOML column map → dry run with plan id → apply approved plan → PII-free audit log | `_evaluaciones/cuaderno/scripts/dry-run.py` | – | 2 | Released v0.1.17 |
| S8 | `canvas-assignments` | Markdown + TOML front matter (points, group, dates, types, rubric) → idempotent create/update → rubric attach | – | `assignments-create` (removed) | 2 | Released v0.1.17 |
| S10 | `canvas-course-setup` | New term: course pick, non-interactive `config init`, `.gitignore` hardening, stale `_variables.yaml` link report | – | `course-setup` (removed) | 2 | Released v0.1.17 |
| S2 | `canvas-assess` | Live context snapshot → `assess setup --anonymize` → AI pass → sanitize comments → instructor review → `submit` dry-run → `--confirm` | `scripts/canvas/{build-portafolio-context,apply-assess,sanitize-comments}.py`, `_evaluaciones/exámenes/examen_1/evaluacion-portafolio/README.md` | `assess-setup`, `assess-ai-pass`, `assess-refine`, `assess-submit` | 3 | Planned |
| S4 | `canvas-snapshot` | Read-only pull of modules/assignments/pages/dates to `_data/canvas/*.json`; audit vs. local links (stale URLs, unpublished, missing dates/rubrics) | – | `course-overview`, `grading-overview` (partial) | 3 | Planned |
| S5 | `canvas-dates` | Bulk due-date manifest → review → guarded apply | `scripts/canvas/{canvas-date-dry-run,apply-canvas-due-dates}.py` | – | 3 | Planned |
| S6 | `canvas-rubrics` | Rubric CSV → validate → `rubrics import` → `attach` | `_evaluaciones/exámenes/rúbricas/*.csv` | `rubrics-create` | 3 | Planned |
| S9 | `canvas-quiz-reports` | `quizzes reports download` → item analysis / reflection summaries | `_evaluaciones/exámenes/encuesta/` | – | 3 | Planned |

Batch order (decided 2026-12-03): vet batch 1 before starting batch 2; batch 3 last. Releases: batch 1 → v0.1.16, batch 2 → v0.1.17 (after its CLI work, same release), batch 3 → v0.2.0. S2 carries the most risk (student grades) and is deliberately last.

When a new skill replaces a legacy one, delete the legacy Pi skill in the same change (as with `discuss-announce`). Claude commands are untouched until v0.1.19, which retires them (see *Skill install*).

## Batch 1 – implemented (branch `feat/pi-skills`, commit `3ff52ab`)

### Packaging fix

- `pyproject.toml`: `[tool.hatch.build.targets.wheel.force-include]` maps `.pi/skills` → `dauber/_bundled/pi-skills` and `.claude/commands` → `dauber/_bundled/claude-commands`. The sdist `include` list covers both trees.
- `src/dauber/cli/commands.py`:
  - `_resolve_source()` prefers `_bundled/` (wheel) and falls back to the repo tree (source/editable).
  - `_pi_skill_names()` discovers every directory with a `SKILL.md`; the hard-coded `_PI_SKILL_NAMES` list is gone.
  - Pi installs copy whole skill directories (`shutil.copytree`, ignoring `__pycache__`/`*.pyc`). `--overwrite` replaces the directory.
  - Output line changed from `Installed NAME/SKILL.md` to `Installed NAME/`.
  - A missing source exits 1 with `No Pi skills found in …`.
- `.gitignore`: `src/dauber/_bundled/`.
- Tests (`tests/cli/test_commands.py`): existing Pi tests adapted; added whole-directory copy, bundled-source preference, and missing-source tests. Full suite: 366 passed, 4 deselected. ruff clean.
- Verified: `uv build --wheel` → `uvx --isolated --from <wheel> dauber commands install --pi` installs all skills including `scripts/` and `references/`.

### S0 `dauber`

```text
.pi/skills/dauber/
├── SKILL.md               # sections 1–8: preflight, credentials, reads, write protocol, content, language, FERPA, project context
├── scripts/context.py     # read-only preflight; --json, --base, --require TOOL
└── references/commands.md # full command map with R/W/W!/L classification (dauber 0.1.15)
```

### S1 `canvas-announcements`

```text
.pi/skills/canvas-announcements/
├── SKILL.md
└── scripts/announcement.py
```

Helper behaviour:

- Source: `<dir>/YYYY-MM-DD-slug.md`; the first ATX heading becomes the title and is removed from the body.
- Course: `--course`, else `canvas_course_id` from merged config.
- Preview by default; no Canvas calls. `--html-out FILE` writes the HTML.
- `--check-remote` runs a read-only `discussions list --announcements` and flags same-title announcements.
- Warnings: local images, past-dated source, prior publish of this file (from the log, with same/different content hash).
- `--publish` requires `--confirm PUBLISH`, checked **before** any Canvas call. It stops on a local or remote duplicate unless `--allow-duplicate` is passed. `--pinned` is optional.
- Success appends `{published_at, source, course, title, sha, id, published, post_at, lock_at, html_url}` to `dauber/logs/announcements.jsonl` (v0.1.18; before that `<dir>/.canvas-announcements.jsonl`).
- Verified with a stub `dauber` on PATH: guard ordering, duplicate block, log write. **Not yet run against live Canvas.**

### Docs updated

README (Pi install table), CHANGELOG (Unreleased), AGENTS.md (`.pi/skills/` layout note), and the legacy `course-setup` skill's reference to `/discuss:announce`.

## Batch 1 – remaining before merge

- [x] Live vetting in spa282 (2026-12-03, read-only): `context.py --require pandoc` merged config and listed `_env.sh`; preview of `_anuncios/2026-08-22-bienvenida.md` rendered; `--check-remote` (with `_env.sh` sourced in the same command) flagged the posted announcement id 496007; `--publish` without `--confirm` exited 2 before any Canvas call.
- [ ] Real publish once a genuine announcement is due (do not post a test announcement to a live course; use sandbox course `23788` if a publish test is needed sooner).

- [x] Commit – landed as one commit (`3ff52ab`) rather than the planned two; not worth rewriting.
- [x] Released as v0.1.16 on 2026-12-03 (packaging fix + batch 1 only).
- [x] Global install from PyPI 0.1.16; spa282 local copy removed.

## Credential command (v0.1.17) – released

Implementation: `src/dauber/core/credentials.py` (`load_config`, `run_key_command`), called lazily from `DauberContext.config`; `async_command` turns `CredentialError` into a one-line error. Verified live 2026-12-03 with `pass show API/CANVAS_API_KEY` (`dauber --test` → `Connected as …`, no env vars).

Decided 2026-12-03. Agents run each command in a fresh shell, so `source _env.sh && dauber …` must be repeated and every course repo needs its own `_env.sh`. Move the secret lookup into dauber itself, keeping the environment variable.

Resolution order for the API key (first hit wins):

1. `CANVAS_API_KEY` environment variable (unchanged; CI, sandboxes, `_env.sh` keep working).
2. `canvas_api_key_command` from the **global** config, e.g.

   ```toml
   # ~/.config/dauber/config.toml
   canvas_api_key_command = "pass show API/CANVAS_API_KEY"
   canvas_base_url = "https://wakeforest.instructure.com"
   ```

3. Neither → clean one-line error naming both options, exit 1 (no traceback).

Rules:

- Global config only. A local `dauber/config.toml` lives in a course repo that may be shared or cloned; it must not be able to make dauber execute commands. Ignore the key there and warn.
- Execute with `shlex.split` and `subprocess.run` (no shell), `timeout=` (default 30s, allows a GUI pinentry), stdin inherited only when a TTY is attached. Use the first line of stdout, stripped (`pass` convention: secret on line 1).
- On non-zero exit, empty output, or timeout: error names the command and its exit status; include stderr (pass/gpg stderr carries no secret). Never print, log, or cache the key on disk.
- Run lazily: only when a command actually needs Canvas (`DauberContext.config`), once per process. `config show`, `commands install`, `--help` must not trigger it.
- `CANVAS_API_KEY_COMMAND` env var overrides the config key (testing, per-shell switch).
- Base URL: `CANVAS_BASE_URL` env, else plain `canvas_base_url` in global config (not a secret; no command needed). **No default host** (decided 2026-12-03): missing base URL is an error, checked before the key command runs. Also global-only.
- `config show` displays the command string, never its output. `context.py` reports the key *source* (`env`, `command`, `missing`) without running the command unless `--check-credentials` is passed.
- Skill update: `dauber` SKILL.md credentials section – "try `dauber --test`; if it fails, fall back to a project `_env.sh`"; keep the never-print rules.

Tests: env wins over command; command success (stub script echoing a fake key + trailing lines); non-zero exit; timeout; empty output; local-config key ignored; command not executed for `config show`.

## Batch 2 – plan

Common acceptance criteria for every workflow skill:

- Frontmatter `name` matches the directory; the description states what and when; it declares the `dauber` skill as a prerequisite.
- Helper script under `scripts/`: dry-run default, write only with `--confirm TOKEN`, guard checked before any Canvas call, reads dauber output via temp files (pattern: `announcement.py::dauber_json`), JSONL or CSV audit log next to the source.
- Course from config; no hard-coded IDs.
- Tested with a stub `dauber` on PATH (see the batch 1 test approach); live read test in a course repo; write test in sandbox `23788`.
- Legacy Pi skill removed, README table updated, CHANGELOG entry.

Per-skill notes:

- **S3 `canvas-pages` – Canvas page behaviour (probed live in `23788`, 2026-12-03):**
  - Slug derives from the title with accents folded (`Página Ñ` → `pagina-n`, `[dauber-test]` → `dauber-test-…`). Same title again → `-2` suffix (silent duplicate).
  - Renaming changes the slug; the old slug keeps resolving (redirect) to the new page. So the log must store `page_id` and the current slug, and resolve by GET before update.
  - Body-only updates keep `published` (unlike discussion date edits).
  - `body` on GET has the same theme `<link>` prefix as discussions; compare by containment.
  - Missing slug → 404.
- **S3 `canvas-pages` (implemented 2026-12-03):**
  - Identity = `page_id` + current slug in `dauber/logs/pages.jsonl` (per source path and course; v0.1.18). The script GETs the logged slug first, so Canvas-side renames are followed.
  - Unlogged file whose title already exists in Canvas → refuse with `--adopt SLUG` hint (never a silent `-2` duplicate). Adopting logs the mapping even when the body is unchanged.
  - Preview: CREATE shows HTML; UPDATE shows a text diff (`pages show` stripped `body`, so `body_html` was added). Unchanged title+body → `Action: NONE`, no write.
  - Created unpublished unless `--publish`; module item added once (checked via `page_url`), unpublished.
  - Quarto: `.qmd` refused with a `quarto render` hint (decided on first use: Quarto HTML is a full document, Markdown is the better source for Canvas pages).
- **S7 `canvas-gradebook-sync` (implemented 2026-12-03):**
  - Generalizes spa282 `dry-run.py`: TOML map (`[columns]` CSV header → assignment ID, or `match_by_name` + `column_pattern`), `rule` complete/points, `blank` skip/zero, `skip_rows`, `include_test_student`.
  - **Plan id** = hash of course, CSV, map, decrease flag, unpublished set, and the exact change list. Apply recomputes and refuses on mismatch, which covers both drift (Canvas or file changes) and the reviewed-plan contract.
  - Decreases held unless `--allow-decrease`. Output and logs use user IDs only, with no emails or names; the per-run log is `dauber/logs/gradebook/sync-<stamp>.jsonl` (v0.1.18; gitignored by `canvas-course-setup`).
  - Removed from the spa282 original: the `points_possible → 1` migration. Canvas-side point changes stay a separate, explicit `assignments update` step.
  - Canvas findings (live, `23788`): grading an **unpublished** assignment returns 401 `user not authorized` even with `manage_grades` (dry run now reports a BLOCKER; apply refuses). The Student View test student has no email and is excluded by default. The instructor's own student enrollment can be graded once the assignment is published.
- **S8 `canvas-assignments` (implemented 2026-12-03):**
  - Spec = TOML front matter between `+++` (stdlib `tomllib`; no YAML dependency): `points`, `group` (name or ID), `unlock`/`due`/`lock` (ISO with offset, ordered), `types`, `rubric`, `publish`, `name`. Unknown keys rejected.
  - Identity = assignment ID in `dauber/logs/assignments.jsonl`; same-name unlogged → refuse with `--adopt ID`.
  - Preview lists field-by-field changes plus a description text diff; unchanged → `Action: NONE`.
  - New CLI: `--description[-file]`, `--group` (validated), `update --types`, `assignments groups`, `description_html`.
  - Canvas findings (live, `23788`): unknown `assignment_group_id` silently ignored; **`rubrics attach` was broken** (PUT `/rubrics/:id` JSON → 200, no association) – fixed to POST `/rubric_associations` form data with confirmation; attaching a grading rubric resets points to the rubric total (skill warns on mismatch); unpublished assignments stay unpublished on date/group edits.
- **S10 `canvas-course-setup` (implemented 2026-12-03):**
  - New CLI: `config init --no-input --set KEY=VALUE` (rejects unknown and global-only keys). The helper `scripts/setup_course.py` derives id/code/title/term/year from Canvas and calls it after `apply --confirm WRITE`.
  - `_env.sh` template dropped: the credential command made it unnecessary. The skill sends users to `dauber config global` for credentials instead.
  - `.gitignore` entries appended under a marker comment, idempotent; audit in `dauber/logs/setup.jsonl` (v0.1.18).
  - `links` subcommand reports Canvas URLs pointing at another course ID; fixing item IDs stays a user conversation (they differ between course copies).
  - Found while testing: `courses enrollments` reported one role per user and hid the Student View test student. Fixed: `roles`, `is_student`, `is_test_student` fields; `include[]=test_student`.

## Batch 3 – notes

- **S2:** Pre-assessment stays draft: `--reviewed`, never `--approved` by the agent. Instructor approves. Sanitize student-visible comments; instructor-only notes go to a separate file. Criterion order comes from the dossier, not assumptions.
- **S4:** Read-only. Natural dependency for S3, S5, S8 (ID lookups, current state). Consider making it batch 2 if lookups become repetitive.
- **S5:** Manifest CSV with current/proposed columns; refuse when the current Canvas value drifted since the manifest was built (pattern in `apply-canvas-due-dates.py`).

## CLI gaps surfaced (candidate issues)

| Gap | Impact on skills | Suggested release |
|---|---|---|
| Credentials need `_env.sh` sourced in every agent command | Boilerplate in every skill call; per-repo `_env.sh` copies | v0.1.17 (credential command, above) |
| `discussions create/update` take `--message` on argv only | Long HTML bodies pass through argv; fine so far but fragile | v0.1.17 (`--message-file`) |
| No delayed-post/lock for announcements | Filename date cannot schedule; skill posts immediately | v0.1.17 |
| `config show` ignores `--format json` | Skills use `context.py` instead | v0.1.17 |
| Missing `CANVAS_API_KEY` raises a traceback, not a clean error | Noisy agent output | v0.1.17 (with credential command) |
| `discussions show` strips HTML from `message` | Cannot diff a posted announcement against its source | v0.1.17 (add `message_html`; decided 2026-12-03) |
| `pages create/update` lack `--body-file`; unclear whether `pages show` strips HTML | S3 diff/update | Done (v0.1.17) |
| `assignments create/update` lack description and assignment-group flags | S8 | Done (v0.1.17) |
| No file upload, QTI import, New Quizzes | Out of scope for skills | Backlog |

Done (2026-12-03): `announcement.py` writes HTML to a temp file and passes `--message-file`; `--post-at WHEN` (ISO with offset or `filename@HH:MM`) and `--lock-at` schedule the post. Verified live in `23788`: a delayed announcement is absent from the student view until its time. Canvas quirks: `posted_at` is set at creation even when delayed (duplicate labels prefer `delayed_post_at`); announcements cannot be drafts.

## Audit logs (v0.1.18)

Decided 2026-12-03 (user): a separate logs folder, one per course repo.

```text
dauber/logs/
├── announcements.jsonl    # commit
├── pages.jsonl            # commit – also the source → page map
├── assignments.jsonl      # commit – also the source → assignment map
├── setup.jsonl            # commit
└── gradebook/             # gitignored: grades per Canvas user ID are student records
    └── sync-<timestamp>.jsonl
```

- Project root = nearest ancestor of the source (or CSV) holding `dauber/config.toml`; without one, the source's own directory.
- `source` in records is the path relative to the project root (POSIX). Before, `canvas-pages` and `canvas-assignments` matched on file name, so two `guia.md` files in different folders shared one page; tests cover the collision.
- Migration without surprises: reads merge a legacy `.canvas-*.jsonl` next to the source in memory (converted keys); the first write copies it into the new log behind a `{"migrated_from": …}` marker. Previews never write; legacy files are never deleted.
- `context.py` reports the folder and warns when `gradebook/` exists but is not ignored (uses `git check-ignore`).
- Each script carries its own small copy of the log helpers (skills install as independent directories, so no shared module).

## Skill install (v0.1.19)

Decided 2026-12-06 (user). One canonical skill tree, installed into the course repo only, readable by every harness that follows the Agent Skills standard, with a version check against stale copies.

### Why

- Editing one skill per harness is the duplication this release removes. The skill format is already harness-neutral: `<skill-dir>/scripts/…` is plain text that the model resolves from the skill path the harness lists. The only harness-specific text was one mention of `.pi/skills/` in the `dauber` skill.
- Global installs (`~/.pi/agent/skills/`, `~/.claude/skills/`) collide with dotfile-managed harness configs (the user manages Pi and Claude through nix-darwin/home-manager). A repo install also pins each course repo to the dauber version it was set up with.

### Discovery (checked 2026-12-06)

| Harness | Reads `.agents/skills/` | Native project path | Source |
|---|---|---|---|
| Pi | Yes, from cwd up to the git root | `.pi/skills/` | `docs/skills.md` |
| Codex | Yes | – | OpenAI skills docs; `codex-rs/core-skills/src/loader.rs` |
| Claude Code | No (feature requests #16345, #107421 closed) | `.claude/skills/` | code.claude.com/docs/en/skills |

Claude Code follows a symlinked skill folder in `.claude/skills/` and loads a skill once even when several paths point to it (Claude Code docs). pnpm uses the same layout (`.claude/skills` → `../.agents/skills`, pnpm/pnpm #14995, verified with both Codex and Claude Code). Other harnesses (Cursor, Gemini CLI, opencode) reportedly read `.agents/skills/`; not verified.

### Design

- **Canonical source:** the repo's `.pi/skills/` moves to `.agents/skills/`. Pi and Codex discover it while developing dauber; the wheel bundles it as `dauber/_bundled/skills`.
- **Command:** `dauber skills install [--claude] [--force] [--dry-run]` and `dauber skills status` (`--format json`).
- **Target:** project root = nearest ancestor with `dauber/config.toml`, else the git root, else cwd (with a warning). Never the home directory. Install must work before config exists, since `canvas-course-setup` creates it.
- **Copy, not symlink**, from the bundle: the bundle lives in the Python environment and moves on every upgrade.
- **Manifest:** `.agents/skills/.dauber-skills.json` with `{dauber_version, installed_at, skills: {name: sha256 of the skill's files}}`. Each installed `SKILL.md` also gets `metadata.dauber-version` stamped in its frontmatter at install time (`metadata` is a spec field). The stamp is never written in the source tree, so releases need no skill edits.
- **Upgrade:** reinstall replaces skills whose hash matches the manifest (unmodified), removes skills the manifest lists but the new release dropped, and refuses to overwrite a locally edited skill (hash mismatch) unless `--force`. Skills not in the manifest (the user's own) are never touched.
- **Claude Code (`--claude`):** per-skill relative symlinks `.claude/skills/<name>` → `../../.agents/skills/<name>`. Per skill, so a project's own Claude skills coexist. Relative, so links survive cloning. An existing non-symlink entry with the same name is reported, not replaced.
- **Committing is the user's call.** dauber neither commits nor ignores the installed skills. `skills install` prints both options once (commit for clones that work immediately; ignore to keep repos lean).
- **Legacy copies:** `skills status` and the stale check flag dauber skills in `./.pi/skills/` (project; shadows `.agents/skills/` in Pi) and in `~/.pi/agent/skills/` / `~/.claude/skills/` (report only; dauber never writes to home).

### Stale check

- Every dauber command reads the manifest at the project root (no Canvas call, no hashing; a stat plus a small JSON read) and prints one line to **stderr** when: skills are older than dauber (`run dauber skills install`); skills are newer than dauber (`upgrade dauber`); legacy dauber skills exist in `./.pi/skills/`. stdout stays clean for `--format json`.
- Silent when there is no manifest (repo does not use skills), and for `skills`, `config`, `--version`, `--help`. Opt out: `DAUBER_NO_SKILL_CHECK=1` or `skill_check = false` in config.
- `context.py` (dauber skill preflight) reports the same version comparison, so agents see it before a workflow starts.

### Migration from 0.1.18

- `dauber commands install` stays one release as a deprecated alias: `--pi` maps to `skills install`; `--global` and the Claude-command paths exit with a message pointing to `skills install` and the dotfiles note. Removed in v0.2.0.
- `.claude/commands/` (11 legacy slash commands) is deleted from the repo and the wheel. The legacy Pi skills remain bundled until batch 3 replaces them.
- Users remove old global copies (`~/.pi/agent/skills/<dauber skills>`) themselves; `skills status` lists them.

### Acceptance

- Tests: fresh install; reinstall unchanged (no-op); upgrade replaces unmodified and removes dropped skills; local edit blocks without `--force`; user skill untouched; `--claude` symlinks relative and idempotent; existing non-symlink conflict reported; project-root resolution; stale-check messages (older, newer, legacy `.pi/skills/`) on stderr only; opt-out; no check for `config`/`skills`.
- Wheel smoke test: `uvx --from <wheel> dauber skills install` in a temp repo.
- Manual: Pi lists the skills from `.agents/skills/`; one Claude Code session confirms the symlinked skills load and `<skill-dir>/scripts/…` resolves. If it does not, change the skill text to a harness-neutral instruction ("scripts/ next to this SKILL.md"); do not rewrite to `${CLAUDE_SKILL_DIR}`, because the symlink target is shared with Pi and Codex.

## Follow-ups found during batch 2

- `commands install` only adds. After 0.1.17 the replaced legacy skills (`course-setup`, `content-publish`, `assignments-create`) lingered in `~/.pi/agent/skills/` until deleted by hand. Resolved by the v0.1.19 manifest (see *Skill install*).
- Project copies of dauber skills shadow the global install (Pi uses the first one it finds). spa282 removed its copies on 2026-12-03. Resolved by the v0.1.19 stale check (legacy `.pi/skills/` warning).

## Open decisions

1. **Release mapping (resolved 2026-12-03):** v0.1.16 = packaging fix + batch 1; v0.1.17 = credential command + announcement CLI ops + small CLI fixes + batch 2 and its CLI gaps (revised 2026-12-03: batch 2 folded into v0.1.17; developed on `feat/credential-command`, draft PR); v0.2.0 = batch 3 + legacy removal + Claude adapter decision.
2. **Claude Code adapters (resolved 2026-12-06, v0.1.19):** one canonical `.agents/skills/` tree installed per repo; Claude Code gets per-skill symlinks via `skills install --claude`; `.claude/commands/` retired. See *Skill install (v0.1.19)*. History: Claude Code now reads Agent Skills from `.claude/skills/<name>/SKILL.md`, the same format. Option A: install the same skill directories to `.claude/skills/` and retire `.claude/commands/`. Option B: keep generating slash commands. A removes the duplicate-source problem outright. `<skill-dir>` path references in skill text work in both.
   - **Recommendation (2026-12-03, not yet decided):** Option A. Claude Code docs (code.claude.com/docs/en/skills) say custom commands "have been merged into skills", discover `.claude/skills/<name>/SKILL.md` (and `~/.claude/skills/`), let skills bundle scripts, and provide `${CLAUDE_SKILL_DIR}`; a skill beats a same-named command. It does not read `.agents/skills/`. Keep `.pi/skills/` canonical and add `dauber commands install --claude` that copies the same directories. Verify in a real Claude Code session before deciding: (1) whether our `<skill-dir>` placeholder resolves (else rewrite it to `${CLAUDE_SKILL_DIR}` at install); (2) that "read the `dauber` skill first" loads reliably. Today `.claude/commands/` has only the 11 older commands and none of the `canvas-*` workflows.
3. **Skill-script tests (resolved 2026-12-03):** `tests/skills/` runs each helper as a subprocess with stub `dauber`/`pandoc` on PATH (`conftest.py`: `stub_env.respond("<group> <cmd>", json)`, `stub_env.calls()` records argv and `--message-file` content). CI lints `.pi/skills/`. Every batch-2 script ships with a test module.
4. **Audit log location (resolved 2026-12-03, shipped v0.1.18):** one `dauber/logs/` per course repo; see *Audit logs* below.
