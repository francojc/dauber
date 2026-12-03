---
name: canvas-pages
description: Publish a local Markdown or HTML file as a Canvas page – create it once, then update the same page in place on later runs (no duplicates), with a text diff preview, optional module placement, and an audit log. Use when putting course content, instructions, or resources from the repo onto Canvas pages.
compatibility: Requires dauber >= 0.1.17, Python 3.11+, and Pandoc for Markdown. Read the `dauber` skill first.
---

# Canvas pages

Local file → HTML → preview (with diff) → approval → create or update → optional module placement → audit log.

**Read the `dauber` skill first.** Preflight, credential, and write-protocol rules apply.

## Safety rules

- Preview is the default and makes no Canvas writes (it does read Canvas to find the page and diff it).
- Pages are created **unpublished** unless the user asks for `--publish`. Publishing makes the page visible to students; say so when asking for approval.
- Run `--apply --confirm APPLY` only after the user approved the exact preview (title, state, diff/body, module).
- Never use `--adopt` on your own initiative: it hands an existing Canvas page (possibly hand-edited in Canvas) to this file. Ask first and show the diff.
- Updating a page that is already published changes what students see immediately; flag that in the approval request.

## How identity works

`dauber/logs/pages.jsonl` (project root) maps each source path to its Canvas `page_id` and slug; a pre-0.1.18 `.canvas-pages.jsonl` next to the source is imported on the first write. Later runs update that page, even if it was renamed in Canvas (the old slug redirects; the log records the new one). If the file is not in the log but Canvas already has a page with the same title, the script refuses to create a duplicate and suggests `--adopt SLUG`. Commit the log (no student data).

## Workflow

1. Preflight (`dauber` skill, `--require pandoc` for Markdown).
2. Source:
   - Markdown: first nonblank line `# Title` (any ATX level) becomes the page title and is removed from the body. Otherwise pass `--title`.
   - HTML: sent as-is; `--title` is required.
   - Quarto (`.qmd`): refuse; render first (`quarto render file.qmd --to html`) and pass the HTML, or use plain Markdown. Quarto HTML output includes a full document; prefer Markdown for Canvas pages.
3. Preview:

   ```bash
   python3 <skill-dir>/scripts/page.py paginas/guia.md [--module 12345] [--publish]
   ```

   Shows `Action: CREATE | UPDATE <slug> | NONE`, the target state, and either the HTML (create) or a text diff against Canvas (update). Review every `WARNING:` line (local images do not upload; same-title pages).
4. Apply after approval, same arguments plus the guard:

   ```bash
   python3 <skill-dir>/scripts/page.py paginas/guia.md [--module 12345] [--publish] --apply --confirm APPLY
   ```

5. Report the `URL:` line, the action, and the published state.

To find a module ID: `dauber --format json modules list > /tmp/dauber-modules.json`, then match by name and confirm with the user.

## Failure handling

| Situation | Action |
|---|---|
| Pandoc missing | Stop; never send raw Markdown |
| Same-title page exists, not in log | Stop; show both, ask whether to `--adopt SLUG` or retitle |
| Logged page deleted in Canvas | Preview warns; apply re-creates it and logs the new ID |
| Local images | Upload is not supported; host them elsewhere or add them in Canvas by hand |
| Write fails | Report the last error line; re-run preview before retrying |
