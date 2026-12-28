# 0003: The new checks stay out of the evaluation

Status: Accepted
Date: 2026-12-26

> **Note of 28 December 2026:** `check_one.py` can now take both choices, and then it runs the new checks too. The text below is as it was decided.

## Why this came up

The user now chooses a document type and a font, and two new checks run: non-breaking spaces and spacing. The evaluation compares the checks with labelled sample documents. Those labels were written before the new checks existed. The samples contain 78 ordinary spaces in text such as `30 days`, and the new check would report each one. None is labelled, so every correct finding would count as a false alarm.

## What we chose

The evaluation makes no choices. It keeps the Calibri 11 pt style in `config.yaml` and runs only the checks it was built for. The new checks are listed in `CHECKLIST_SKILLS`, not `RULE_SKILLS`, and run only when a user has made both choices. A test compares a new evaluation run with the saved results, and fails if anything changes.

## Other options

- **Label the samples again for the new checks.** This would give the new checks a score, but every saved result would have to be produced again, and the AI runs cost money.
- **Correct the spaces in the samples.** This changes the text sent to the AI checks, so the saved results would no longer describe the same documents.

## What it costs us

- No evaluation score covers the new checks. Only tests with made-up examples do.
- There are two ways to run a check: with choices, from the API, and without, from the evaluation, `check_one.py` and the Streamlit app. The last two do not show the new checks.
