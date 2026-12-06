---
name: canvas-gradebook-sync
description: Reconcile Canvas grades with an external gradebook export (e.g. a publisher workbook CSV) – join students by email, map CSV columns to Canvas assignments, preview every grade change with a plan id, and write only the approved plan, with drift and grade-decrease guards and a PII-free audit log. Use when importing or syncing scores from an outside platform into Canvas.
compatibility: Requires dauber >= 0.1.17 and Python 3.11+. Read the `dauber` skill first. Writes student grades; explicit approval required.
---

# Canvas gradebook sync

External CSV + map → dry run (counts, per-assignment table, plan id) → user approval of that plan id → apply → audit log.

**Read the `dauber` skill first.** Preflight, credential, FERPA, and write-protocol rules apply. This skill writes grades students see.

## Safety rules

- The dry run is the default. Apply only with `--apply --confirm APPLY --plan-id ID`, where `ID` is the plan id from the dry run the user approved in this conversation.
- Apply recomputes the plan. If the CSV, the map, Canvas grades, or publish states changed since the dry run, the plan id differs and the script refuses. Re-run the dry run and get approval again.
- Grades that would go **down** are held by default. Pass `--allow-decrease` only after the user reviewed and approved lowering them (it changes the plan id).
- Canvas refuses grades on **unpublished** assignments (it answers "unauthorized"). The dry run reports a `BLOCKER`, and apply refuses. Publishing makes the assignment visible to students, so ask before publishing.
- **FERPA:** the CSV and roster contain student emails and names.
  - Keep them out of git; the `canvas-course-setup` skill adds `**/*gradebook*.csv`.
  - Do not paste rows into chat.
  - Script output and logs use Canvas user IDs only. Logs go to `dauber/logs/gradebook/sync-<time>.jsonl`, which holds grades per user ID: keep it out of git (the `canvas-course-setup` skill gitignores it; verify with `git check-ignore`).
  - Do not send the CSV to external services.
- The Student View test student is excluded unless the map sets `include_test_student = true`.

## Map file (TOML)

```toml
email_column = "student email"   # CSV header holding emails
skip_rows = 1                    # e.g. a "max points" row under the header
rule = "complete"                # complete: >0 → 1, 0 → 0 | points: raw score (≤ points_possible)
blank = "skip"                   # skip: leave Canvas alone | zero: blank counts as 0

[columns]                        # CSV header = Canvas assignment ID
"A. Análisis. (Capítulo 1 - p. 13)" = 706001
"Practiquemos el vocabulario (Capítulo 1 - p. 16)" = 706002
```

Or, instead of `[columns]`, set `match_by_name = true` and optionally `column_pattern = "Cap[íi]tulo"` to map CSV headers equal to Canvas assignment names.

With `rule = "complete"` the Canvas assignments should be worth 1 point. Check `points_possible` in `dauber assignments list` and fix it with the user first, using `assignments update --points 1`.

## Workflow

1. Preflight (`dauber` skill). Confirm the CSV path and that it is gitignored.
2. Draft the map with the user. List assignments read-only (`dauber --format json assignments list > /tmp/dauber-assignments.json`). Propose `[columns]` entries or `match_by_name`, and confirm the rule and blank policy.
3. Dry run:

   ```bash
   python3 <skill-dir>/scripts/sync.py --csv cuaderno/export.csv --map cuaderno/map.toml
   ```

   Report to the user:
   - Changes, unchanged, blank, held, and not-enrolled counts.
   - The per-assignment table (new / up / down / held).
   - Unmapped columns.
   - Any `BLOCKER`.
   - The plan id.

   Ask for explicit approval of that plan id.
4. Apply after approval:

   ```bash
   python3 <skill-dir>/scripts/sync.py --csv cuaderno/export.csv --map cuaderno/map.toml \
     --apply --confirm APPLY --plan-id 7c52427a8e3e
   ```

5. Report ok/failed counts and the log path. Re-run the dry run: it should show `Changes: 0`.

## Failure handling

| Situation | Action |
|---|---|
| `plan changed since the dry run` | Re-run the dry run; show what changed; get fresh approval |
| `BLOCKER: unpublished` | Ask whether to publish; then re-run the dry run |
| Held decreases | Show counts per assignment; `--allow-decrease` only on explicit approval |
| Map column or assignment not found | Fix the map; nothing was written |
| Score exceeds `points_possible` (points rule) | Check the CSV scale or the Canvas points; nothing was written |
| Some writes failed | The log lists them (`ok: false`, error); fix the cause, re-run the dry run (successful cells now show as unchanged), apply the new plan |
