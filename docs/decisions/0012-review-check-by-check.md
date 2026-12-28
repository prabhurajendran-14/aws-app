# 0012: The review goes check by check

Status: Accepted
Date: 2026-12-28

## Why this came up

The first Review page showed every finding of the document at once, in blue and red. In a long document the marks of ten checks covered each other, and it was hard to see what was left. Red also looked like an error, although it only meant that a person had to decide.

## What we chose

- **The first screen is a list of checks.** A person opens one, and the document shows the marks of that check only. The check and the finding are in the address, so a refresh or a link opens the same place.
- **Green, amber and red have one meaning each.** Green: the app can fix it. Amber: a person has to decide. Red: a blocked copy, an error or deleting. A word always says the same as the colour.
- **Apply all rule fixes covers the rule checks only.** AI findings are decided one at a time, because the AI can be wrong.
- **A finding that needs a person has two buttons.** Where words can be typed: Replace wording and Keep as written, with Correct in Word as a small link under the field. Elsewhere: Correct in Word and Keep as written. The API still offers the same actions.
- **The field starts with the words in the document,** not with the advice of the AI. The advice is a sentence for a person and not exact words, so it stays above the field.
- **The original text has its own endpoint,** `GET /runs/{run_id}/original`. The page asks for it only when a person chooses Original, so opening the Preview does not get slower.

## Other options

- **All marks at once, with filters.** Closer to the old page, but a person has to set the filters before the page is clear.
- **The original inside `/result`.** One request less, but every Preview of a long document would send its text twice.
- **A button that puts the advice of the AI into the text.** Fewer clicks, but it would write a sentence such as "Use the full name" into the document.

## What it costs us

- **One more click** to open each check, and no view with the marks of all checks together.
- **Two findings of different checks in the same words are seen apart.** When one is already changed, the other says that it has to wait for an undo.
- **Correct in Word is less in view** where words can be typed, because it is a link there.
- **Old links to a document still work.** They open the list of checks.
