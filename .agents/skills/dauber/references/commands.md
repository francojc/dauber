# dauber command map

Generated against dauber 0.1.17 (skills commands: 0.1.19; assess: 0.1.20). Verify flags with `dauber <group> <cmd> --help` if something fails.

Global flags go **before** the group: `dauber --format json <group> <cmd> …`. All course-scoped commands accept `--course/-c CODE_OR_ID` and fall back to `canvas_course_id` from config.

Legend: **R** read-only · **W** writes to Canvas · **W!** destructive or student-visible · **L** local files only.

## Setup

| Command | Kind | Notes |
|---|---|---|
| `dauber --test` | R | Prints `Connected as …` |
| `dauber --config` | R | Shows base URL and timeout; token is masked as `***` |
| `dauber config show` | L | Merged config with sources; `--format json` → `{key: {value, source}}` |
| `dauber config init [--base DIR]` | L | Interactive; writes `./dauber/config.toml` |
| `dauber config global` | L | Interactive; writes global config |
| `dauber skills install [--claude] [--force] [--dry-run]` | L | Installs these skills into the repo's `.agents/skills/`; ask before running |
| `dauber skills status` | L | Installed skills vs. this dauber |

## Courses

| Command | Kind | Notes |
|---|---|---|
| `courses list [--concluded]` | R | Teacher courses; code ↔ ID lookup |
| `courses show` | R | |
| `courses enrollments` | R | Contains PII |

## Modules

| Command | Kind | Notes |
|---|---|---|
| `modules list [--items] [--search TEXT]` | R | |
| `modules show MODULE_ID` | R | |
| `modules create NAME [--position N] [--unlock-at ISO] [--sequential] [--publish]` | W | |
| `modules update MODULE_ID [--name] [--position] [--publish/--unpublish]` | W | |
| `modules delete MODULE_ID` | W! | Explicit user instruction only |
| `modules items list\|show` | R | |
| `modules items create\|update` | W | See `--help` for item types |
| `modules items delete` | W! | Explicit user instruction only |

## Pages

| Command | Kind | Notes |
|---|---|---|
| `pages list [--published/--unpublished] [--search] [--sort]` | R | |
| `pages show PAGE_URL` | R | `PAGE_URL` is the slug (old slugs redirect after renames); `body` stripped, `body_html` raw |
| `pages create TITLE [--body HTML \| --body-file F] [--publish] [--front-page] [--editing-roles]` | W | Body is HTML; same title twice → slug `-2` (duplicate) |
| `pages update PAGE_URL [--title] [--body HTML \| --body-file F] [--publish/--unpublish]` | W | Retitling changes the slug |
| `pages delete PAGE_URL` | W! | Explicit user instruction only |

## Assignments

| Command | Kind | Notes |
|---|---|---|
| `assignments list` | R | |
| `assignments groups` | R | Group IDs for `--group` |
| `assignments show ID` | R | Includes attached rubric; `description` stripped, `description_html` raw |
| `assignments create NAME [--points] [--unlock-at] [--due] [--lock-at] [--types a,b] [--group ID] [--description HTML \| --description-file F] [--publish]` | W | Dates ISO 8601 with offset; validates unlock ≤ due ≤ lock; group validated |
| `assignments update ID [--name] [--points] [--unlock-at] [--due] [--lock-at] [--clear-*] [--types a,b] [--group ID] [--description HTML \| --description-file F] [--publish/--unpublish]` | W / W! | W! when the assignment has submissions (grades, deadlines) |

## Discussions and announcements

| Command | Kind | Notes |
|---|---|---|
| `discussions list [--announcements]` | R | Rows include `delayed_post_at`, `lock_at`, `pinned`, `html_url` |
| `discussions show TOPIC_ID` | R | `message` is HTML-stripped; `message_html` is the raw body (Canvas may prepend a theme `<link>`) |
| `discussions create TITLE [--message HTML \| --message-file F] [--announcement] [--publish] [--pinned] [--delayed-post-at ISO] [--lock-at ISO]` | W / W! | `--announcement --publish` notifies students immediately unless `--delayed-post-at` is set; announcements cannot be drafts |
| `discussions update TOPIC_ID [--title] [--message HTML \| --message-file F] [--publish/--unpublish] [--pin/--unpin] [--delayed-post-at ISO \| --clear-delayed-post-at] [--lock-at ISO \| --clear-lock-at]` | W / W! | Date edits keep the current published state (dauber resends it; Canvas would otherwise publish drafts) |

## Rubrics

| Command | Kind | Notes |
|---|---|---|
| `rubrics list` / `rubrics show ID` | R | |
| `rubrics create --file JSON` | W | |
| `rubrics import --csv FILE` | W | Canvas-format CSV |
| `rubrics attach RUBRIC_ID ASSIGNMENT_ID [--use-for-grading]` | W | With grading, Canvas sets the assignment's points to the rubric total |

## Assessment pipeline

| Command | Kind | Notes |
|---|---|---|
| `assess setup ASSIGNMENT_ID [--output FILE] [--anonymize] [--exclude-graded] …` | R → L | Fetches submissions and rubric into a local JSON dossier (default `dauber/assessments/`, ignored by git); config supplies language, level, formality |
| `assess load FILE` | L | Summary stats |
| `assess update FILE USER_ID [--rubric-json JSON] [--comment] [--reviewed] [--approved]` | L | Edits the dossier only |
| `assess submit FILE ASSIGNMENT_ID` | R | Dry run (default): reads current grades, lists who would be graded and who is skipped |
| `assess submit FILE ASSIGNMENT_ID --confirm` | W! | Posts grades and comments for approved records; skips students already graded in Canvas |
| `assess submit FILE ASSIGNMENT_ID --confirm --overwrite-graded` | W! | Also replaces existing grades; explicit user instruction only |

## Grading

| Command | Kind | Notes |
|---|---|---|
| `grading submissions ASSIGNMENT_ID [--anonymize]` | R | PII unless anonymized |
| `grading show ASSIGNMENT_ID USER_ID [--anonymize]` | R | |
| `grading submit ASSIGNMENT_ID USER_ID GRADE [--comment]` | W! | Immediate, student-visible |
| `grading submit-rubric ASSIGNMENT_ID USER_ID FILE [--comment]` | W! | |

## Quizzes (Classic)

| Command | Kind | Notes |
|---|---|---|
| `quizzes list [--search]` / `quizzes show ID` | R | |
| `quizzes resolve-assignment ASSIGNMENT_ID` | R | |
| `quizzes reports list\|show` | R | |
| `quizzes reports create\|download` | R | Asks Canvas to generate a report (no course content changes); CSV may contain PII |

## Not supported (as of 0.1.17)

- File uploads, QTI quiz import, New Quizzes.
