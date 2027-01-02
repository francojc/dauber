---
name: assess-submit
description: Submit approved assessments to Canvas gradebook with rubric-based grading
---

# Submit Assessments - Send Approved Grades to Canvas

Submit approved assessments from the JSON file to the Canvas gradebook.

## Task Overview

Review approved assessments, preview submission, and send grades to Canvas with safety checks.

## Step 1: Locate Assessment File

- If the user names a file, use it.
- Otherwise look in `dauber/assessments/` for `{course_id}_{assignment_id}_*.json` and use the newest. Files from dauber 0.1.19 or earlier may be in `.claude/assessments/`.
- If no assignment was given and the folder holds files for more than one, ask which one. Never guess.
- If there is no file, stop and tell the user to run the `assess-setup` skill first.

Tell the user which file you are using.

## Step 2: Load and Validate Assessment File

Read the assessment JSON file using the Read tool. Validate structure and compute statistics.

Display validation summary:

```
Assessment File Status
======================

File: {assessment_file_path}
Assignment: {assignment_name}
Course: {course_name}

Assessments Overview:
  Total submissions: X
  Reviewed: Y (AI-evaluated)
  Approved: Z (ready to submit)
  Not reviewed: W

Score Statistics (approved only):
  Average: {avg} / {points_possible} pts
  Range: {min} - {max} pts
```

## Step 3: Dry Run Preview

Run the dauber CLI submit command without `--confirm` to get a dry run:

```bash
dauber --format json assess submit {assessment_file_path} --course {course_id} {assignment_id}
```

This reads current Canvas grades and changes nothing. The JSON lists `would_submit` (`user_id`, `points`) and `skipped` (`user_id`, `reason`). Use it to decide who appears where, and take criterion detail from the assessment file:

```
Submission Preview (DRY RUN)
============================

WILL BE SUBMITTED (Z approved):
  User {user_id} - {total_pts}/{points_possible} pts
    - {criterion1}: {pts1}/{max1}
    - {criterion2}: {pts2}/{max2}
    - ...
  (list all criteria from rubric)

WILL BE SKIPPED:
  User {user_id} - not approved (needs review)
  User {user_id} - already graded in Canvas (protected)
  ...

```

## Step 4: Confirm Submission

Ask user for confirmation:

```
Ready to submit Z approved assessments to Canvas?

This will:

  - Submit grades for Z students
  - Skip X unapproved assessments
  - Post rubric scores and feedback to Canvas
  - Make those grades and comments visible to students (unless the grade
    posting policy is manual)

Continue? (Y/n)
```

Use your question tool (or plain chat) with:

- Question: "Submit approved assessments to Canvas gradebook?"
- Options: ["Yes - submit to Canvas", "No - cancel submission"]

## Step 5: Submit to Canvas

**If user confirms YES**:

Run the dauber CLI submit command with `--confirm`:

```bash
dauber --format json assess submit {assessment_file_path} --course {course_id} {assignment_id} --confirm
```

Report results:

```
Submission Complete
===================

Successfully Submitted: X students
  User {user_id} - {total_pts}/{points_possible} pts posted to Canvas
  ...

Skipped:
  Not approved: Y students
  Already graded in Canvas: Z students (protected)
  ...

Failed (errors): W students
  User {user_id} - Error: {error_message}
  ...

Grades Posted to Canvas: X/{total_submissions}
```

**If user cancels**:

- Report: "Submission cancelled. No grades posted to Canvas."
- Exit without making changes

## Post-Submission Summary

```
Final Summary
=============

Assignment: {assignment_name}
Course: {course_name}

Grading Complete:
  X students graded in Canvas
  Y students pending approval

Class Performance (submitted grades):
  Average: {avg}/{points_possible} pts ({percentage}%)

  Criterion Averages:
  - {criterion1}: {avg1}/{max1} pts
  - {criterion2}: {avg2}/{max2} pts
  - ...
  (list all criteria from rubric)

Assessment File: {file_path}
  Left unchanged; keep it as the record of what was submitted

Next Steps:
  - Review skipped assessments if any
  - Check Canvas gradebook to verify grades posted
  - Follow up with students who didn't submit
```

## Error Handling

- If no approved assessments: Report warning, ask if user wants to review assessments first
- If submission fails for any student: Report error but continue with others
- If Canvas API error: Report error with details, preserve assessment file
- If assessment file not found: Report error, tell user to run the `assess-setup` skill first

## Important Notes

- ALWAYS runs dry-run preview first before actual submission
- ONLY submits assessments explicitly marked as "approved"
- **Protects existing Canvas grades** (dauber 0.1.20 or later): students who already have a grade or rubric assessment are skipped, including those who resubmitted after grading. Check `dauber --version` first; older versions overwrite
- `--overwrite-graded` turns that protection off. Use it only when the user asks to replace specific existing grades, and show the current and new scores first
- If dauber warns that Canvas saved rubrics but no grade, tell the user: the assignment's rubric is not used for grading, so no score was recorded
- dauber refuses a file built for a different course or assignment
- Preserves assessment file as audit trail
- No grades can be submitted without human approval
- After a partial failure, rerunning retries only the students who were not graded

Begin submission process now.
