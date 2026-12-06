---
name: dauber
description: Core conventions for operating Canvas LMS through the dauber CLI – course config, credentials, read vs. write commands, JSON handling, Markdown-to-HTML, FERPA, and the preview → approval → confirm write protocol. Load before any dauber or Canvas task, and before other dauber workflow skills (canvas-announcements, etc.).
compatibility: Requires dauber on PATH and Python 3.11+. Canvas access needs CANVAS_API_KEY and CANVAS_BASE_URL in the environment.
---

# dauber – core conventions

Shared ground rules for every Canvas task. Workflow skills (`canvas-announcements`, …) assume this file has been read and add only their workflow-specific steps.

## 1. Preflight

Run once per task, from the course project root:

```bash
python3 <skill-dir>/scripts/context.py            # add --require pandoc etc. as needed
```

It reports merged course config (local `./dauber/config.toml` over global `~/.config/dauber/config.toml`), credential sources (never values), any `_env.sh` helpers in the project, missing tools, and whether the repo's installed skills match the dauber on PATH. It never calls Canvas.

- Skills version warning (from `context.py`, or a `dauber: repo skills are from …` line on stderr from any command) → tell the user. Older skills: offer `dauber skills install` and run it only with their approval (it rewrites `.agents/skills/`). Newer skills: the user should upgrade dauber. Either way, continue the task unless the user says otherwise.

- No `canvas_course_id` → ask the user, or offer `dauber config init`. Do not guess.
- Use config values instead of hard-coding: `canvas_course_id`, `course_code`, `feedback_language`, `formality`, `language_level`, `anonymize`.
- dauber commands fall back to `canvas_course_id` when `--course` is omitted. Still pass `--course` explicitly in any write command so the target is visible in the preview.

## 2. Credentials

- dauber (≥ 0.1.17) resolves credentials itself. API key: `CANVAS_API_KEY` env, else `CANVAS_API_KEY_COMMAND` env, else `canvas_api_key_command` in the **global** config (e.g. `pass show API/CANVAS_API_KEY`). Base URL: `CANVAS_BASE_URL` env, else `canvas_base_url` in the global config. There is no default host.
- Preflight reports the key *source* (`env`, `command (global config)`, `missing`) without running the command.
- Start with plain `dauber --test` (prints `Connected as …`). If it reports a missing key or base URL and the project has an `_env.sh` (preflight lists them), source it **in the same bash call**; each tool call is a fresh shell:

  ```bash
  source path/to/_env.sh >/dev/null && dauber --test
  ```

- If neither works, stop and ask the user how credentials are provided. Do not search `pass`, keychains, or dotfiles on your own, and do not edit the global config without asking.
- Never print, echo, log, or write the token. No `echo $CANVAS_API_KEY`, no running the key command yourself, no `env | grep CANVAS`, no `set -x` around credential loading.
- `canvas_api_key_command` and `canvas_base_url` in a *local* `dauber/config.toml` are ignored (a cloned repo must not run commands or redirect the token).

## 3. Reading Canvas

- Always use `dauber --format json …` (global flag, **before** the subcommand) for anything you will parse.
- Save output to a file, then read or process the file. Do **not** pipe dauber into an interpreter (`dauber … | python3`); tirith blocks pipe-to-interpreter, and files make runs reproducible:

  ```bash
  dauber --format json assignments list --course 83356 > /tmp/dauber-assignments.json
  ```

- Use `/tmp/dauber-*` for scratch. Persist snapshots inside the project only when the user wants them versioned, and never if they contain student data.
- Resolve names to IDs by listing and matching. If more than one item matches, show the candidates and ask.
- Known quirks:
  - `discussions show` returns `message` with HTML stripped; use `message_html` for the posted body (Canvas may prepend a theme `<link>`; compare by containment, not equality).
  - Announcements cannot be drafts. To prepare one without notifying students, use `--delayed-post-at`.

See `references/commands.md` for the full command map with read/write classification.

## 4. Writing to Canvas – protocol

Every Canvas mutation follows the same five steps. No exceptions for “small” changes.

1. **Build locally.** Produce the exact payload (title, HTML body, dates, points, IDs) from versioned source files where possible.
2. **Preview.** Show the user the target course, the object (new vs. existing ID), and the exact payload. For bulk changes, show a diff table (current → proposed).
3. **Approval.** Wait for explicit approval of *that* preview. Approval of an earlier draft does not carry over to edited content; regenerate and re-preview after any change.
4. **Execute** with the guard the workflow defines (`--confirm …` for helper scripts, `--confirm` for `assess submit`). Guards are mechanical safety nets, not a substitute for user approval.
5. **Report** the Canvas response (IDs, published state) and keep the audit record in the project's shared log folder (see *Audit logs* below).

Further rules:

- Prefer creating content **unpublished** unless the user asks to publish. Announcements and grades are visible to students the moment they are published; say so in the preview.
- Never delete (`modules delete`, `pages delete`) without the user naming the item explicitly in this conversation.
- Never retry a failed write blindly. Report the exact non-secret error, re-read the current Canvas state, then propose next steps.
- Dates: Canvas stores UTC. Always pass ISO 8601 **with offset** (e.g. `2026-12-09T19:00:00-05:00`) and echo back the local time in the preview.

## 5. Content format

- Canvas bodies (pages, announcements, discussions, assignment descriptions) are HTML. dauber passes `--message` / `--body` through unchanged. Prefer `--message-file` for anything longer than a sentence (no shell quoting). **Never send raw Markdown.**
- Convert with Pandoc:

  ```bash
  pandoc SOURCE.md --from=gfm --to=html5 --wrap=none
  ```

- No Pandoc → stop and report. Do not hand-write HTML as a fallback without user approval.
- Local images and attachments do not survive. Flag them in the preview; they need a separate upload path.

## 6. Language

- Skill instructions are in English. Student-facing text (announcements, feedback, page content) uses `feedback_language` from config.
- Match `formality` and, for language courses, `language_level`. Respect project conventions in `AGENTS.md` (e.g. regional usage).
- If `feedback_language` is empty, ask before drafting student-facing text.

## 7. Student data (FERPA)

- Use `--anonymize` (or config `anonymize = true`) for `assess setup`, `grading submissions`, and `grading show` unless the user asks otherwise for a specific reason.
- Anonymization keeps `user_id` and strips names and emails. It does **not** scan submission text.
- Keep submissions, rosters, assessment JSON, and grade CSVs out of git. Check `.gitignore` before writing them inside the project; add entries if needed and tell the user.
- Do not paste student work or identities into external services (web search, TypeSafe, etc.).

## 8. Project-specific context

Course repos may keep their own notes (IDs, rubric criterion order, folder layout) in `AGENTS.md`, READMEs, or project-specific skills (`.agents/skills/`, `.pi/skills/`, `.claude/skills/`). Read them; they take precedence over generic defaults here but never over the safety rules in sections 2, 4, and 7.

## 9. Audit logs

Workflow skills append JSONL audit records to **`dauber/logs/`** in the project root (the directory holding `dauber/config.toml`):

| File | Written by | Commit? |
|---|---|---|
| `announcements.jsonl` | `canvas-announcements` | yes |
| `pages.jsonl` | `canvas-pages` (also the source → page map) | yes |
| `assignments.jsonl` | `canvas-assignments` (also the source → assignment map) | yes |
| `setup.jsonl` | `canvas-course-setup` | yes |
| `gradebook/sync-<time>.jsonl` | `canvas-gradebook-sync` | **no** – grades and Canvas user IDs are student records; `canvas-course-setup` gitignores this folder |

Records are keyed by the source file's path relative to the project root, so same-named files in different folders do not collide. Logs written next to a source file by dauber ≤ 0.1.17 (`.canvas-*.jsonl`) are read automatically and copied into the new log on the first write; the old file is left in place and can be deleted. Previews never write logs.
