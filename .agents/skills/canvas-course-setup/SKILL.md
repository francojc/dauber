---
name: canvas-course-setup
description: Set up or re-point a course repo for dauber – pick the Canvas course, write dauber/config.toml, add .gitignore entries that keep student data out of git, and find Canvas links that still point to an old course copy. Use for a new term, a new course repo, or when dauber says no canvas_course_id is configured.
compatibility: Requires dauber >= 0.1.17 and Python 3.11+. Read the `dauber` skill first.
---

# Canvas course setup

Course repo ↔ Canvas course: config, git hygiene, link audit. Canvas is only read; all writes are local files.

**Read the `dauber` skill first.** Preflight, credential, and write-protocol rules apply.

## Safety rules

- `plan` is a dry run. Run `apply … --confirm WRITE` only after the user approved the plan output.
- Never touch credentials. `canvas_base_url` and `canvas_api_key_command` belong in the global config; the script refuses them. If preflight shows them missing, ask the user to run `dauber config global` (or `dauber config init`, which prompts for them) in their own terminal.
- Do not edit `_variables.yaml` or other content files without the user's go-ahead; the `links` report is input for that conversation.

## Workflow

1. **Preflight** (`dauber` skill). If `dauber --test` fails, stop and resolve credentials first.
2. **Find the course** (read-only):

   ```bash
   python3 <skill-dir>/scripts/setup_course.py courses --match "SPA 282"
   ```

   Add `--all` for concluded courses. Several matches (sections, old terms) → show them and ask; never guess.
3. **Gather what Canvas cannot provide.** Use existing values from `dauber/config.toml` when present and confirm them. Otherwise ask, ideally in one round:

   | Key | Values |
   |---|---|
   | `level` | undergraduate / graduate / professional |
   | `feedback_language` | e.g. English, Spanish |
   | `formality` | casual / formal |
   | `language_learning` | true / false |
   | `language_level` | ACTFL level, or `NA` |
   | `anonymize` | true (default; FERPA) / false |

   `canvas_course_id`, `course_code`, `course_title`, and – when the Canvas term reads like `Spring 2027` – `term` and `year` are derived automatically. `--set` overrides any of them.
4. **Plan** (dry run; reads Canvas for a course summary):

   ```bash
   python3 <skill-dir>/scripts/setup_course.py plan --course 90001 \
     --set feedback_language=Spanish --set formality=casual \
     --set language_learning=true --set "language_level=Intermediate Mid" \
     --set level=undergraduate --set anonymize=true
   ```

   Show the user the config lines, Canvas summary (students, assignments, modules), and `.gitignore` additions.
5. **Apply** after approval, with the identical arguments plus the guard:

   ```bash
   python3 <skill-dir>/scripts/setup_course.py apply --course 90001 … --confirm WRITE
   ```

   This runs `dauber config init --no-input --set …` (existing keys you did not set are kept), appends missing `.gitignore` entries under a marker comment, and logs to `dauber/logs/setup.jsonl` (a pre-0.1.18 `dauber/setup-log.jsonl` is moved there).
6. **Links audit** (local, no Canvas calls):

   ```bash
   python3 <skill-dir>/scripts/setup_course.py links --course 90001
   ```

   Reports Canvas URLs in `_variables.yaml` (or `--file PATH`) that point to another course ID – typical after copying last term's repo. Item IDs (assignments, quizzes, pages) change between course copies, so fixing them needs a lookup, not a find-and-replace. Offer to do that with the user.
7. **Verify:** `dauber --test` and `dauber courses show` (no `--course`) should resolve the new course from config. Suggest committing `dauber/config.toml`, `.gitignore`, and `dauber/logs/` except `dauber/logs/gradebook/`, which is gitignored (none of the committed files contain secrets or student data).

## `.gitignore` entries added when missing

`.claude/assessments/`, `dauber/assessments/`, `_evaluaciones/entregas/`, `**/rosters/`, `**/*roster*.csv`, `**/*gradebook*.csv`, `_data/canvas/*submissions*.json`, `dauber/logs/gradebook/`. If the project keeps student data elsewhere, add those paths by hand and tell the user.

## Failure handling

| Situation | Action |
|---|---|
| `dauber --test` fails | Stop; follow the `dauber` skill credentials section |
| Course not found | Re-run `courses --all --match …`; check the ID with the user |
| `--set` rejected | Unknown key or credential key; fix the argument, do not edit TOML by hand |
| `config init` fails | Report the last error line; nothing else was written |
