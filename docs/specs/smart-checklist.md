# Smart checklist with approved fixes

Status: Approved
Approved by and date: project owner, 26 December 2026. The owner extended sections 3 and 4 the same day, then approved the review screen, typed replacements, a stricter "Same words" check and the two answers for a flag (sections 2 and 5 to 10). On 27 December 2026 the owner asked for the real look of the text and for moving on after a decision (section 10), and for a change report (section 11).

## The problem

Document teams check formatting by hand against a list. The right rule often depends on the type of document, and small fixes, such as adding non-breaking spaces, are repeated many times. The app finds some problems today, but it uses one fixed style and cannot correct anything.

## What it must do

### 1. Ask two questions before checking

| Choice | Options |
|---|---|
| Document type | US, or European / financial / marketing |
| Font | Arial 10 pt, Times New Roman 12 pt, or Calibri 11 pt |

The user picks one font, and the document is checked against that one only. A document in any other font is still accepted, and its text is reported as the wrong font.

Findings with the same wrong font and size are shown as one line with a count, with the separate findings underneath.

The advice on a wrong font depends on the cause:

- Text changed by hand: "Clear the direct formatting on this text."
- The paragraph's style or a character style has the wrong font or size: the style is named with the chosen font, as in "Change the Normal style to Times New Roman 12 pt."
- All of these that apply.

A font name that is a CSS word, such as "inherit" or "initial", is not a real font. The finding says "This text has no real font name, probably because it was pasted from a web page", with the same advice.

The font and size are worked out the way Word does it: formatting by hand, then the character style, then the paragraph style and the styles it is based on, then the document defaults. Theme fonts count at every level.

### 2. Run the checklist on the body text

**Fix** means the app suggests a correction and a person approves it. **Flag** means the app shows the problem and a person corrects it in Word. For the three AI checks, the person can also type the correction in the app (section 5).

| # | Check | Action | State |
|---|---|---|---|
| 1 | Non-breaking spaces | Fix | New |
| 2 | Spacing between sentences and words | Fix | New |
| 3 | Quotes all curly or all straight | Fix | Later, once the app is live |
| 4 | Placeholders left in | Flag | Exists |
| 5 | Font and size | Fix | Exists as a flag, with one fixed font |
| 6 | Same justification throughout | Flag | Later, once the app is live |
| 7 | Hard page breaks | Flag | Later, once the app is live |
| 8 | Real heading styles used | Flag | Exists |
| 9 | Headings stay with the text below them | Fix | Later, once the app is live |
| 10 | Clause numbers in order | Flag | Exists |
| 11 | Tracked changes, comments or highlighting left in | Flag | Exists |
| 12 | Defined terms consistent (AI) | Flag, or type a replacement | Exists as a flag |
| 13 | Cross-references correct (AI) | Flag, or type a replacement | Exists as a flag |
| 14 | Party names consistent (AI) | Flag, or type a replacement | Exists as a flag |

A bold paragraph that contains a web address is not reported by check 8.

Each check ends as Pass, To fix, Needs a person, or Not checked with a reason.

### 3. Rules for non-breaking spaces

In the examples, `°` stands for a non-breaking space.

| Where | Example |
|---|---|
| After Article, Section, Subsection, Clause, Paragraph, Subparagraph, Exhibit, Series, Rule, Title, Appendix or Schedule, and their plurals, when a number, letter or bracketed reference follows | `Section°4`, `paragraph°(a)` |
| Between a month and a day (1 to 31), in either order | `January°5`, `5°January`, `5th°January` |
| After Mr., Mrs., Ms. and Dr. | `Dr.°Smith` |
| After Mr, Mrs, Ms and Dr without a full stop, when a capitalised name follows | `Mr°Smith` |
| After a single bracketed label, including after a word such as condition, item, paragraph or clause | `(a)°the Supplier`, `condition (a)°is met`, `paragraph°(2)°applies` |
| Between a number and day, week, month, year, hour or time, or their plurals | `30°days`, `2°weeks`, `24°hours` |
| The same with business, working or calendar before the period | `30°business days`, `30°calendar months` |
| Between a number and million or billion | `$25°billion` |
| The same when the number is in brackets | `thirty (30)°days`, `five (5)°years`, `thirty (30)°business days` |

No change is suggested where the word is used normally, such as "this section explains".

- Headings are checked as well as body text.
- Any number from 1 to 31 after a month counts as a day, so "In March 12 people attended" becomes "In March°12 people attended".
- A year is not a day. "January 2026" and "2026 January" are not changed.
- A number that belongs to a reference is not a quantity. "Clause 5 time is of the essence" becomes "Clause°5 time is of the essence".
- When days, weeks, months, years, hours or "times" follow the number, it is a quantity. "Send Schedule 30 days before" becomes "send Schedule 30°days before", and "send Schedule 30 business days before" becomes "send Schedule 30°business days before".
- A number in brackets is a label only when it starts a list item, or follows a word such as paragraph, clause, section, condition, item, part, point, step or note. "Thirty (30) units" and "a loss of (25) compared with" are not changed.
- Labels joined by "and", "or" or "to" are left alone. Nothing changes after the brackets in "conditions (a) and (b) are met", "(a) or (b)" and "paragraphs (a) to (c)".
- A number means digits. "Thirty days" is not changed.
- "Time" and "times" count in lower case only. "5 Times Square" is not changed.
- "May" is a month only when it is used as one. "The Supplier may 5 times a year" becomes "the Supplier may 5°times a year", and the space before the 5 stays as it is.
- No other words are on this list. "10 minutes" is not changed.

### 4. Rules for spacing

These apply to body text only, not to headings.

- **US:** two spaces after a full stop, colon or question mark that is followed by more text. A closing quote or bracket may come in between, as in `the "Fee." The Supplier`.
- **European, financial or marketing:** one space.
- When a blank of underscores directly follows a colon, as in "By: ____ (the Supplier)", US documents have one space.
- Any other run of two or more spaces becomes one.
- A gap that mixes ordinary and non-breaking spaces counts as a run of spaces. A single non-breaking space is left alone.
- Abbreviations, initials, decimals, times and web addresses do not end a sentence, as in "e.g. this", "No. 5", "J. Smith", "Acme Ltd. shall", "10:30" and "4.2".
- Some text can be read both ways in a US document, such as "Acme Ltd. The Supplier" or "Schedule B. The fee". One space and two spaces are both accepted there.
- Tabs, line breaks, spaces at the start of a line or paragraph and spaces at the end of a line or paragraph are left alone.
- A number or letter at the start of a paragraph, such as "1. The Supplier", "2.1. Fees", "a. Payment" or "iv. Term", is not the end of a sentence. It never gets a second space.
- If a space must also be non-breaking, the non-breaking rule wins. "Dr.°Smith" never gets a second space. The two checks never suggest a change to the same space.

- Every finding from checks 1 and 2 keeps its exact start and end position in the paragraph text, and the exact replacement. The same mistake twice in a paragraph gives two findings with different positions.

### Rules for the font fix

- One fix covers one paragraph. It sets the chosen font and size on all the wrong text in it, and changes nothing else. Bold, links and other formatting stay.
- The font is set on the text itself. The styles in the document are not changed.
- A fix says what it will set, such as "Set the wrong text in this paragraph to Arial 10 pt." A flag keeps the advice from section 1, for correcting it in Word.
- Bold lines that look like headings count as body text, so they are fixed too and stay bold.
- Text in a symbol font, such as a Wingdings tick, is not reported and not changed.
- The whole paragraph stays a flag, with the reason, if it has tracked changes, or if any of its wrong text is in an automatic cross-reference or another part that the app cannot change. The user can mark it "correct in Word".

### 5. Let the user approve fixes one by one or together

- The user downloads a corrected `.docx` built from the fixes they accept.
- **Accept** or **Reject** on a single fix, showing the text before and after.
- **Accept all** for one check.
- **Accept all fixes** for the whole document. The app first shows how many fixes each check will make and asks for confirmation.
- The user can untick any fix before confirming.
- Accept all never touches flagged items, because each one needs a decision. A paragraph that cannot be fixed is skipped, and the rest are still fixed.

**Typing a replacement.** For defined terms, cross-references and party names, the user can type new text for the highlighted words.

- It counts as an approved change, and can be undone like any other.
- Only the highlighted words can be replaced. The user cannot edit anything else.
- The new text keeps the formatting of the words it replaces.
- The app sets the spaces in the new text by the rules for the document type, and shows the final text before the user confirms.
- The new text cannot be empty, and has at most 500 characters.

**Marking a flag.** The user can mark any flag as **correct in Word**, a real problem to correct there, or as **not a problem**.

### 6. Let the user undo at any time

- The uploaded file is never changed. The app saves the list of decisions, and builds the corrected document from the original plus the accepted fixes.
- **Undo** on any accepted fix or typed replacement, in any order, without affecting the others.
- **Undo all** for one check, or for the whole document.
- Undo still works after a refresh or after closing the page, until the document is deleted (see How long documents are kept).
- A file already downloaded does not change. The user downloads a new copy after an undo.
- The history records each accept, reject, typed replacement, marked flag and undo, with the reviewer's name and the time.

### 7. Check each fix before offering it

The app tries every fix on a temporary copy first. It is offered only if both checks pass:

1. **Right place.** The text to change is still exactly where the finding says it is.
2. **Only the intended change.** Nothing changes except the spaces, quote marks or formatting that the rule covers. No word, number or other punctuation changes. For a typed replacement, nothing changes outside the highlighted words.

If either fails, the item becomes a Flag with the reason, so a person looks at it.

### 8. Check the whole document before the download

After the fixes are applied, the corrected copy must pass three checks:

1. **Same words.** Its text is identical to the original, except for the changes the user typed. Spaces and quote marks may differ only where an accepted fix changed them.
2. **Same document.** It opens, has the same number of paragraphs and tables, and keeps bold, italics and other formatting that no fix was meant to change.
3. **Checklist again.** The rule checks run on the new copy. Every accepted fix is gone from the results, and no new problem has appeared.

If any check fails, the download is blocked and the app names the check and the fix involved. For "Same words" it gives the place, the original text, the new text and the fix that caused it. The user can undo that fix and try again.

### 9. Show whether the document is ready

| Result | Meaning |
|---|---|
| **Ready** | All three checks passed, and every fix and flag has a decision |
| **Draft** | All three checks passed, but some items are still undecided or a check could not run. Can be downloaded, and the app lists what is left |
| **Blocked** | One of the three checks failed. Cannot be downloaded |

A flag is decided when a person marks it "correct in Word" or "not a problem", or types a replacement. The final summary lists the ones still to correct in Word.

### 10. Show the document on the review screen

- The document text is in the centre, with every finding highlighted.
- The API returns every paragraph in order, and the findings with their positions.
- Where the document has a table, the screen shows a placeholder.
- The text can be read but not edited, except by typing a replacement as described in section 5.
- After Accept, Reject, "correct in Word" or "not a problem", the screen moves to the next undecided item. It says what was saved, with an Undo beside it. An undo goes back to that item and stays there.
- The screen shows how many items are decided, in words and as a bar.
- The text is drawn with its real font, size, colour, bold and italic, as it stands after the accepted fixes. This is for reading only: no check, fix or safety check uses the colour, bold or italic.
- A text colour that is too pale to read on white is drawn in the normal text colour. The document's own underlines are not drawn, because an underline means "fixed" here.

### 11. Give a change report

- A page opened from the Download page. It can be printed or saved as a PDF through the browser's print window.
- It starts with the document name, the document type, the font, when it was checked, the result, and the number of fixes and typed changes.
- Then every decision that counts now, in the order of the document: check, before, after, action, person and time. Undone decisions are left out.
- Then what is still open, and what was not checked.
- The app does not save the report. It is made from the saved history each time, so it is gone once the document is deleted.

## What it won't do

These are not checked in this version, and every report says so:

- Tables, headers, footers and footnotes. If the document has tables, the report gives their number.
- Font and spacing in headings
- Paragraphs whose font could not be read, with their number

Known limits of the font fix:

- Automatic list numbers and bullets keep their old font, because Word takes it from the paragraph mark or the list and not from the text. After a fix, "1." can be in the old font next to text in the new one.
- New text typed in Word later can still get the old font, because the styles are not changed.

The report also names each AI check that did not run, with the reason. This list does not change the status of the report.

Left for future development:

- Page numbers, margins, section breaks, table of contents and the order of definitions
- Correcting flagged items automatically
- Editing any other text in the app
- Accepting or rejecting tracked changes
- Removing non-breaking spaces that are already in the document, such as in blank lines pasted from a web page.

## How we will know it works

- Each rule has tests for text that should change and similar text that should not.
- The same document gives different spacing results for the US and European choices.
- `thirty (30) days` gets a non-breaking space before "days".
- Accept all, then Undo all, gives a document with the same text and formatting as the original.
- Undoing one fix leaves every other accepted fix in place.
- Checking the corrected copy finds none of the accepted fixes still outstanding.
- A deliberately broken fix that changes a word is caught before it is offered, and again before the download.
- Two fixes in the same place, such as `Dr. Smith`, do not damage each other.
- A document with undecided items shows Draft, never Ready.
- A typed replacement changes only the highlighted words, keeps their formatting, and can be undone.
- Bold, links and tracked changes survive a fix that crosses them.
- The review data holds every paragraph in order, with a placeholder for each table.
- The original file is identical before and after.
- After deletion, no document text or file name is left in storage, the database or the logs.
- The existing tests still pass, and the evaluation results for the existing checks do not get worse.

## Cost and security

- The new checks are rules, so they add no AI cost.
- Test documents are made up. No workplace documents or guidelines go in this repository.

### How long documents are kept

- The uploaded file, the corrected copy, any text quoted from them and any text the user typed are deleted automatically about 24 hours after upload.
- **Delete now** removes them straight away.
- The upload page says this before the user chooses a file.
- Only information without document text is kept: the date, the number of findings per check, the decisions, the cost and the time taken. The file name is removed too.
- Files are private and encrypted while stored. Document text is never written to the logs.
- Text sent for the AI checks is also covered by the AI provider's own retention period, and the upload page says so.

## Build order

Each step is its own pull request.

1. The two choices, plus checks 1 and 2.
2. The review data, accept, reject, accept all, typed replacements, undo, the safety checks, and the corrected download.
3. Font and size as a fix (check 5).
4. Once the app is live: quotes, justification, page breaks and headings (checks 3, 6, 7 and 9). The owner moved these on 26 December 2026, to keep the proof of concept small.

Deleting documents (see How long documents are kept) comes with the S3 and DynamoDB work, after step 3 and before the app is live. The owner decided this on 26 December 2026. Until it is merged, the app keeps uploaded files and must not be put online.

## Questions

None open.
