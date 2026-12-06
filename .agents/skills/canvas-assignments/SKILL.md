---
name: canvas-assignments
description: Create or update a Canvas assignment from a Markdown instructions file with TOML front matter (points, group, unlock/due/lock dates, submission types, rubric) – idempotent per file, with a field-by-field change preview, rubric attachment, and an audit log. Use when putting an assignment, task, or exam prompt from the repo onto Canvas or changing its settings.
compatibility: Requires dauber >= 0.1.17, Python 3.11+, and Pandoc. Read the `dauber` skill first.
---

# Canvas assignments

Instructions file + spec → preview (fields and description diff) → approval → create or update → attach rubric → audit log.

**Read the `dauber` skill first.** Preflight, credential, and write-protocol rules apply.

## Safety rules

- Preview is the default (Canvas reads only). `--apply --confirm APPLY` only after the user approved the exact preview.
- Assignments are created **unpublished** unless the spec says `publish = true`. Published assignments are visible to students and appear in their gradebook; flag that when asking for approval.
- Changing points, dates, or the group of an assignment that already has submissions affects students' grades and deadlines; say so explicitly.
- Never `--adopt` an existing Canvas assignment without the user's go-ahead.

## Source format

```markdown
+++
points = 20
group = "Tareas"                      # group name or ID (dauber assignments groups)
unlock = "2027-02-01T08:00:00-05:00"  # ISO 8601 with UTC offset
due = "2027-02-10T23:59:00-05:00"
lock = "2027-02-12T23:59:00-05:00"
types = ["online_text_entry", "online_upload"]
rubric = 555                          # rubric ID; attached and used for grading
publish = false
+++

# Mesa redonda 2 (alternativa)

Instructions in Markdown (become the Canvas description).
```

All front matter keys are optional; unknown keys are rejected. Dates must satisfy unlock ≤ due ≤ lock. If the file has no front matter, ask the user for at least points and due date (the preview warns when they are missing). Rubric IDs: `dauber --format json rubrics list`; create one first with the rubric workflow if needed.

## Identity

`dauber/logs/assignments.jsonl` (project root) maps each source path to its assignment ID; a pre-0.1.18 `.canvas-assignments.jsonl` next to the source is imported on the first write. Later runs update that assignment. An unlogged file whose name already exists in Canvas is refused with an `--adopt ID` hint. Commit the log.

## Workflow

1. Preflight (`dauber` skill, `--require pandoc`).
2. Write or check the source (language and level per config; facts from the repo, not memory).
3. Preview:

   ```bash
   python3 <skill-dir>/scripts/assignment.py tareas/mesa-02.md
   ```

   Shows `Action: CREATE | UPDATE <id> | NONE`, the group, points, dates with local times, rubric status, publish state, and for updates a field-by-field change list plus a description text diff.
4. Apply after approval:

   ```bash
   python3 <skill-dir>/scripts/assignment.py tareas/mesa-02.md --apply --confirm APPLY
   ```

5. Report the `URL:` line and what changed.

## Limits

- Group weights, peer review, and section-specific dates are not handled; do those in Canvas.
- Canvas silently ignores unknown group IDs; dauber validates the group first, and the script refuses unknown group names before any write.

## Failure handling

| Situation | Action |
|---|---|
| Unknown front matter key, bad date, unknown group | Stop before any Canvas call; fix the source |
| Same-name assignment exists, not in log | Stop; show it; ask about `--adopt ID` or renaming |
| Logged assignment deleted in Canvas | Preview warns; apply re-creates and logs the new ID |
| Rubric attach fails | Assignment is saved; report, fix the rubric ID, re-run (attach is retried because it is not yet recorded) |
