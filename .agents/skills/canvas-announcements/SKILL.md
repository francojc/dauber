---
name: canvas-announcements
description: Draft, preview, and publish Canvas course announcements from dated Markdown files (e.g. _anuncios/YYYY-MM-DD-name.md) through dauber, with duplicate checks, an audit log, and an explicit approval gate. Use when writing, revising, reviewing, or posting a Canvas announcement.
compatibility: Requires dauber >= 0.1.17, Python 3.11+, and Pandoc. Read the `dauber` skill first. Publishing requires explicit user approval.
---

# Canvas announcements

Markdown source in the repo → Pandoc HTML → preview → user approval → publish → audit log.

**Read the `dauber` skill first.** Its preflight, credential, and write-protocol rules apply here; this file adds only the announcement workflow.

## Safety rules

- Default is preview only. No Canvas write unless the user explicitly approves the exact preview (course, title, body).
- Publishing without `--post-at` notifies students immediately. With `--post-at`, Canvas holds the announcement and notifies students at that time. Canvas has no draft announcements, so scheduling is the only way to stage one. State which applies when asking for approval.
- Approval of an earlier version does not carry over. Any edit → regenerate → re-preview → re-approve.
- `--confirm PUBLISH` and `--allow-duplicate` are guards you pass only after the user has approved in conversation. Never add them on your own initiative.
- Edit the source file only when the user asks for content changes.

## Source convention

Default directory is `_anuncios/` (Spanish-language courses) or `announcements/`; use whatever the project already has, and ask if neither exists.

```text
_anuncios/YYYY-MM-DD-brief-name.md     # lowercase, hyphen-separated slug
```

First nonblank line is an ATX heading – it becomes the Canvas title and is removed from the body:

```markdown
## Title of the announcement

Body in GitHub-Flavored Markdown.
```

The date in the filename is the intended posting date. It is scheduled in Canvas only when you pass `--post-at` (`--post-at filename@08:00` uses that date at 08:00 local time).

## Drafting

When the user asks for a new announcement:

1. Run the `dauber` preflight (`--require pandoc`). Note `feedback_language`, `formality`, `language_level`, and `course_code`.
2. Gather facts from the repo, not memory: schedule files, assignment pages, `_variables.yaml` or similar for links. If a fact (date, time, room, link) is not in the repo, ask; do not invent it.
3. Write the student-facing text in `feedback_language` at the configured formality. For language courses, keep vocabulary appropriate to `language_level` and follow project conventions in `AGENTS.md`.
4. Keep it short: purpose in the first sentence, bulleted logistics, links as Markdown links with full URLs.
5. Save to the dated file and show it to the user for content review before previewing HTML.

## Preview

From the project root:

```bash
python3 <skill-dir>/scripts/announcement.py _anuncios/YYYY-MM-DD-name.md \
  --html-out /tmp/canvas-announcement.html
```

- Course defaults to `canvas_course_id` from config; pass `--course` to override.
- Add `--check-remote` (read-only Canvas call, needs credentials per the `dauber` skill) to flag announcements already on Canvas with the same title.
- The script also warns about local images, past-dated files, a `--post-at` date that differs from the filename, and earlier publishes recorded in the audit log.
- Add `--post-at WHEN` (and optionally `--lock-at ISO`) to preview a scheduled post. `WHEN` is ISO 8601 with offset (`2026-12-09T08:00:00-05:00`) or `filename@HH:MM`. The preview's `Posts:` line shows the local time; confirm it with the user.

Review with the user:

- Course and title
- Body text, language, and tone
- Dates, times, locations, and links (open-check any URL you changed)
- HTML structure (lists, paragraphs, bold, links)
- Every `WARNING:` line

## Publish

Only after the user approves the exact preview:

```bash
python3 <skill-dir>/scripts/announcement.py _anuncios/YYYY-MM-DD-name.md \
  --publish --confirm PUBLISH
```

If dauber cannot find credentials, prefix with `source path/to/_env.sh >/dev/null &&` (see the `dauber` skill, section 2).

- The script re-renders, re-checks Canvas and the audit log for duplicates, prints the preview again, then calls `dauber discussions create --announcement --publish --message-file …` (plus `--delayed-post-at` / `--lock-at` when scheduled).
- Pass the same `--post-at` / `--lock-at` values that the user approved in the preview.
- If a duplicate is detected it stops. Ask the user; add `--allow-duplicate` only on their explicit go-ahead.
- `--pinned` pins the announcement (ask first).
- On success it appends a record (`published_at`, `source`, `course`, `title`, `sha`, `id`, `post_at`, `lock_at`, `html_url`) to `dauber/logs/announcements.jsonl` in the project root (`source` is the path relative to the project root). This log contains no student data; suggest committing it. A pre-0.1.18 `.canvas-announcements.jsonl` next to the source is imported automatically on the first publish.

Report the Canvas `id`, `html_url`, and, if scheduled, the local posting time to the user.

## Corrections after publishing

Canvas announcements can be edited, but students already received the original notification. Offer:

1. Edit in place – update the source file, regenerate HTML, preview, get approval, then:

   ```bash
   dauber --format json discussions update TOPIC_ID --course COURSE \
     --message-file /tmp/canvas-announcement.html
   ```

   (`TOPIC_ID` is in the audit log.) Re-preview before running.
3. A scheduled announcement that has not posted yet can be moved or cancelled without students seeing anything: `discussions update TOPIC_ID --delayed-post-at NEW` or delete it in Canvas. `--clear-delayed-post-at` posts it **now** (notifies students) – ask first.
2. A short follow-up announcement – usually better for changed dates or times, since edits do not re-notify.

## Failure handling

| Situation | Action |
|---|---|
| Pandoc missing | Stop and report; never send raw Markdown |
| dauber missing or `dauber --test` fails | Stop before any publish attempt |
| Bad filename or missing heading | Stop; propose a corrected name or heading |
| Source changed after preview | Regenerate and re-preview |
| Publish fails | Report the exact non-secret error; check `discussions list --announcements` before any retry |
