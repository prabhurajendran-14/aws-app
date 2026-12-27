# React front end: plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task, in one session without subagents. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: [../specs/smart-checklist.md](../specs/smart-checklist.md), sections 1, 5, 6, 9 and 10. Screens: [../design/screens/](../design/screens/README.md).
Status: Tasks 1 to 4 are approved, 27 December 2026. The last round of polish is built and waits for the owner.

**Goal:** a person can upload a Word document, review every finding and download the corrected copy, in a React page.

**Architecture:** three pages in `frontend/`, and one file that talks to the API. Every decision returns the whole review, so the page shows what the API sent and keeps no rules of its own. In development Vite passes API calls to FastAPI. On AWS, FastAPI serves the built page from the same address.

**Tech stack:** React, TypeScript, Vite, Tailwind, shadcn/ui, Vitest. Latest stable versions, fixed by `package-lock.json`.

## Global constraints

- Work on `feature/react-frontend`. One pull request into `develop`, merged by the owner.
- Follow the screens for layout, colours, fonts and wording. Do not copy their template code. Where a screen and the spec differ, see "Screens and spec" below.
- No company name or logo. The page is called "AI Document QA".
- The browser never decides whether something is a fix, a flag, passed, allowed or ready. It reads what the API says.
- Document text is shown as text. `dangerouslySetInnerHTML` is not used anywhere.
- Every control works from the keyboard and has a readable name.
- No button without a working action. Left out: the access code, "Delete now", 24-hour deletion wording and "Try a sample document".
- Do not change Streamlit (`backend/app/`) or the checks. API answers only gain fields.
- Test text is made up. Tests use the fake AI or a replaced API. The API key is never committed, printed or logged.
- Before every commit, from `frontend/`: `npm run lint`, `npm test`, `npm run build`. When the backend changes, also `ruff check .` and `pytest -q` from `backend/`.

**Extra packages, and why:**

| Package | Reason |
|---|---|
| What the shadcn/ui parts need (Radix slot, class helpers) | They do not work without them |
| `@fontsource-variable/inter`, `@fontsource/tinos` | The approved fonts, served from our own address. The screens load them from Google, which would tell Google about every visitor |
| Testing Library (React, user-event) and jsdom, for tests only | Vitest alone cannot render a page or press keys |
| The linter in the Vite template | `AGENTS.md` asks for `npm run lint` |

There is no router and no data library.

## Theme

Defined once, in `src/index.css`. Components use only the names. The first group is from the screens' README, the second from the screens themselves.

| Name | Value | Use |
|---|---|---|
| `primary`, `primary-hover` | `#004e98`, `#003a72` | Buttons, links, fixes |
| `fix` | `#c5daee` | Highlighted fix |
| `panel`, `panel-light` | `#e8f0f8`, `#f8f9fe` | Pale panels |
| `flag` | `#b3261e` | Flags and Blocked |
| `done` | `#007d80` | Only finished things: "Done" in the checklist, the progress bar, the line under fixed text, the Ready header |
| `ink`, `ink-soft` | `#14171f`, `#4a5160` | Text |
| `flag-pale`, `flag-dark` | `#fbdcd8`, `#8f1d17` | Highlighted flag, changed text when Blocked |
| `typed` | `#d6e5f3` | Text the user typed |
| `desk` | `#e6e9ef` | Behind the document |
| `draft`, `decided` | `#3b4252`, `#5b6272` | Draft header, line under a rejected or dismissed item |
| `edge`, `edge-light`, `divider` | `#8a92a3`, `#b4bac7`, `#d5d9e2` | Borders and lines |

Fonts: `font-sans` is Inter, `font-document` is Tinos.

## Measured before planning

The 30 dev samples went through the API with rules only, as US documents in Arial 10.

- There were 638 findings, 612 of them fixes. All had an exact place.
- 214 pairs of findings overlap, always one inside the other. A wrong font usually covers the whole paragraph, with the spacing findings inside it. Highlights must handle this.
- The place of a spacing finding is the gap alone, but the screen highlights the words around it too.
- For a font fix, `after` is the same as `quote`. `suggested_fix` says what changes.
- A refused upload answers 400 with its message in `error`. Every other error uses `detail`.
- Without an API key every document has `partial: true` and can never be better than Draft.

## What the screens need that the API doesn't provide

Checked against all six screens.

| Missing | Used on | Plan |
|---|---|---|
| The checklist: every check with a readable name, a status and how many are left | Review | **Backend, Task 2** |
| Document type and font in the review answer | Review header | **Backend, Task 2** |
| The place of the words around a spacing fix | Review highlights | **Backend, Task 2** |
| The corrected text, and where the open or failed items are in it | Download, all three | **Backend, Task 4** |
| Passed, Failed or Not run for each safety check. The API lists only the failures | Download | **Backend, Task 4** |
| A suggested word to fill in "Change it to" | Review | The box starts with the words in the document. The advice above it says what is wrong |
| The clause a finding is in, as in "In clause 8" | Download | Shows the text concerned instead. Automatic numbers are not in the text |
| Starting a check and asking "is it ready?" | Upload | Waits for `/check`. Comes with the AWS work |
| The size limit | Upload | "up to 10 MB" is fixed text, as approved. It must be changed together with `config.yaml`. The API decides |
| The same error shape everywhere | All | The API file reads `detail` or `error` |
| Access code, deletion, sample document | Upload, Download | Left out for now |

**Known limits, not to be built:** the document's own underlines, page layout, automatic numbers and table contents. The page says "This view shows the text, not the exact page layout."

## Screens and spec

| Difference | What we do |
|---|---|
| The screen unticks whole checks before "Accept all". The spec lets the user untick any fix | A tick per check, as on the screen. The owner decided on 26 December 2026 that this is enough. A single fix can be rejected first |
| "Accept all" for one check is not a separate button | Leave only that check ticked |
| The document on the screen already shows `°` and `··` before a fix is accepted | **Owner's decision, 26 December 2026.** An open fix shows the spaces as they are now, on blue. An accepted fix or typed replacement shows the new text with a thin blue underline. A rejected fix shows the plain original. An open font fix has only a strong blue line beside the paragraph, with no highlight, so that small fixes stand out. The line is pale once accepted. The colour explanation gains "Underlined: fixed" and "Blue line: wrong font or size" |
| The document on the screen is drawn in one font | **Owner's decision, 26 December 2026.** Text is drawn in the font and size it has now, headings included, so that accepting a font fix is visible. The API sends them (`ParagraphBlock.fonts`). One fixed scale, 1.6 pixels for a point. No font is downloaded: if the computer does not have it, a fallback is drawn. A font finding shows a few words Before and After |
| "Undo everything" acts at once, and there is no undo for one check | Asks first, as the owner decided, with the same ticks per check |
| "Change text" acts at once. The spec shows the final text first | "Change text" shows the final text, then "Confirm" |
| Wrong fonts have no line per font with a count | The checklist gives the count. A font finding says how many others have the same problem, from `font_groups` |
| The upload screen shows part of an agreement | "What we fix": one made-up clause before and after, which follows the chosen type and font, as the owner asked. It is fixed text and checks nothing |
| The upload screen has choices already selected | Nothing is chosen in advance, because a missed choice would give wrong results |

## Decisions

- **Page addresses** are `#/`, `#/review/<run id>`, `#/download/<run id>` and `#/report/<run id>`. A refresh or a bookmark works, which undo needs. No library is needed, and nothing can clash with the API's own `/runs/...` addresses.
- **Waiting for a check.** Pages call `checkDocument()` and get a run ID when the check is finished. On AWS only the inside of that function changes, to start the check and ask until it is ready.
- **Reviewer's name.** Asked on the Upload page, remembered in that browser and shown on the Review page.
- **Highlights.** The paragraph is cut wherever a finding starts or ends. Each piece takes the look of the shortest finding covering it.
- **Every finding can be reached without a highlight**, through the checklist and "Previous" and "Next".
- **Spaces** are drawn as `·` (ordinary) and `°` (non-breaking) in the before and after text, and in the document only at the spaces of an open or accepted fix.
- **Font names come from the document**, so `src/lib/fonts.ts` is the only place that puts them in a style: letters, digits and a few harmless signs, at most 64, in quotes, with a fallback.
- **Time limits:** 10 minutes for a check, 30 seconds for the rest. Nothing is retried automatically, because a second check could cost money.

## Files

| In `frontend/` | Responsibility |
|---|---|
| `vite.config.ts` | Tailwind, tests, and passing `/check` and `/runs` to `http://127.0.0.1:8000` |
| `src/index.css` | The theme |
| `src/App.tsx` | Chooses the page from the address |
| `src/api/client.ts` | **Every** API call, time limits and error messages |
| `src/types/api.ts` | The shapes the API sends, copied from `review/models.py` |
| `src/lib/` | Page addresses, the reviewer's name, highlighted pieces |
| `src/pages/` | `UploadPage`, `ReviewPage`, `DownloadPage`, `ReportPage`, and `HelpPage` from [guided-tour.md](guided-tour.md) |
| `src/components/` | `Paper` (the document), `ExamplePage` (the example beside the upload form), `VisibleSpaces`, `Message`, and the parts of the Review page |
| `src/components/ui/` | The shadcn/ui parts, only those in use |

Tests sit next to the file they test, as `*.test.ts(x)`. `client.ts` gains each function in the task that first uses it:

```ts
class ApiError extends Error { status: number; findingIds: number[] }  // message is safe to show

checkDocument(file: File, documentType: DocumentType, font: FontChoice): Promise<string>  // Task 1: run ID, when finished
getReview(runId: string): Promise<Review>                                                 // Task 1
getReport(runId: string): Promise<Report>                                // Task 2: partial, not_checked, font_groups
decide(runId: string, request: DecisionRequest): Promise<Review>                          // Task 2
previewReplacement(runId: string, findingId: number, text: string): Promise<string>       // Task 3
getResult(runId: string): Promise<Result>                                                 // Task 4
correctedUrl(runId: string): string                                                       // Task 4
```

## Review focus

Inputs the request implies but does not mention. Each has a test in the task shown.

1. A spacing finding inside a wrong-font paragraph: both can be reached, and accepting one leaves the other (Task 2).
2. Document text such as `<b>x</b>`, tabs and double spaces: shown exactly as typed (Task 1).
3. FastAPI is not running, so the answer is empty or not JSON: a plain sentence, never a blank page (Task 1).
4. A finding in an empty paragraph has nothing to highlight: it is still reached with "Next" (Task 2).
5. "Accept all" is refused because of one finding: nothing is saved, the message is shown with the check it is about, so that this check can be unticked or the finding rejected (Task 3).

---

### Task 1: Upload a document and see its text

**Try it:** start both programs, open <http://localhost:5173>, choose a sample from `backend/data/synthetic/dev/`, and read its text on the Review page. Then try a `.pdf`, and try with FastAPI stopped.

**Files:** create `frontend/` with the config, theme, `App.tsx`, `client.ts`, `api.ts`, `UploadPage`, `ReviewPage` (text only), `Paper`, `Message`.
**Produces:** `checkDocument`, `getReview`, `ApiError`; `Paper({ blocks })`; `Message({ children })`, announced to screen readers; `reviewerName()` and `rememberReviewer(name)`.

- [x] **1. Set up the project** with Vite, Tailwind, shadcn/ui and Vitest, with the theme and fonts above and no example content. Lint, test and build pass.
- [x] **2. Test, then write `client.ts`** with `fetch` replaced:
  - `checkDocument` sends `file`, `document_type` and `font` to `/check` and returns `run_id`
  - a 400 with `error` gives that sentence; a 422 or 409 with `detail` gives that sentence and `findingIds`
  - an empty 500 or a failed connection gives "The server did not answer. Check that it is running, then try again."
  - a time limit gives "This is taking too long. Try again later."
- [x] **3. Test, then write `UploadPage`**, laid out as `Main.dc.html`:
  - name, document type, body font and file are all needed, nothing is chosen in advance, and nothing is sent while one is missing. The browser itself points to a missing name or choice; for a missing file the page says "Choose a Word document to upload."
  - the name is remembered and filled in on the next visit
  - "Check document" shows "Checking your document…" and cannot be pressed twice
  - the message for a `.pdf` is the API's: "Only .docx files are accepted, not '.pdf'."
  - after an error the choices are still there, and the message gets the focus
  - success opens `#/review/<run id>`
  - the form can be filled in and sent with the keyboard only
  - it says: "Use made-up documents only for now. Automatic deletion is not built yet, so files stay on the computer running this app. Text for the AI checks is sent to Anthropic, which may keep it for a limited time."
- [x] **4. Test, then write `ReviewPage` and `Paper`, text only:**
  - paragraphs in order, headings as headings, "Table: not checked" for a table, "Part of the document: not shown" for anything else the app cannot read
  - `<b>x</b>` appears as those characters, and double spaces and tabs are kept
  - "This view shows the text, not the exact page layout." and the reviewer's name
  - loading, "Run not found." with a link to Upload, and any other error
- [x] **5. Run the checks and commit:** `feat: upload a document from the React page`

### Task 2: See each finding and decide on it

**Try it:** open a checked document. Click a blue highlight, accept it, undo it. Do the same with only the keyboard. Refresh, and the decisions are still there.

**Files:** modify `backend/src/docqa/review/models.py`, `service.py`, `api_positions.py` and their tests; create `backend/src/docqa/review/checklist.py`, `src/lib/segments.ts`, `HighlightedText`, `Checklist`, `SelectedItem`; extend `Paper`, `ReviewPage` and `client.ts`.
**Produces, backend:** `Review` gains `document_type`, `font` and `checks: list[CheckState]`. `CheckState` has `skill`, `name`, `by_ai`, `status` (`passed`, `to_fix`, `needs_you`, `not_checked`), `total` and `left`. `ReviewFinding` gains `highlight_start`, `highlight_end` and `changes`, the text that an accepted fix or replacement has put in the document, so the browser does not work it out.
**Produces, frontend:** `segments(text, findings): Segment[]`, the paragraph as it is now in pieces, each with its findings, shortest finding first, and the undecided one first when two are on the same words.

- [x] **1. Backend tests, then code, for the checklist.** All ten checks, in this order: Non-breaking spaces, Spacing, Placeholders, Font and size, Heading styles, Clause numbers, Tracked changes and comments, Defined terms, Cross-references, Party names. A check that failed is `not_checked`; without findings `passed`; with at least one flag `needs_you`; otherwise `to_fix`. A decision lowers `left` and does not change the status.
- [x] **2. Backend tests, then code, for the highlight:** `5 January` for the gap in `on 5 January 2027`, the place itself for every other finding, counted the JavaScript way with an emoji in front.
- [x] **3. Test, then write `segments`:** no findings gives one piece; a finding inside another gives three, the middle one with both; two that partly overlap; the pieces always join back to the original text.
- [x] **4. Test, then add highlights** as in `Paper.dc.html`: blue for `kind: "fix"`, red and underlined for `"flag"`. Each finding is one button for the keyboard, with its check and kind in its name. After a decision the text looks as described under "Screens and spec".
- [x] **5. Test, then write the checklist and the selected item** as in `Review.dc.html`:
  - "3 left" or "Done" for each check with findings, then the Passed and Not checked lines
  - choosing a check opens its first undecided finding; Previous and Next go through all of them
  - "We can fix this" or "You decide", the issue, the advice, before and after with visible spaces, `reason` when there is one, and "Found by AI, so please check it." for the AI checks
  - the buttons are exactly those in `actions`: Accept, Reject, Correct in Word, Not a problem, Undo. "replace" gets its button in Task 3
- [x] **6. Test, then connect the actions:** the page shows the review that `decide` returns; buttons are off while saving; after a 409 the message is shown and the review is loaded again. Someone who opens a link without a remembered name is asked for it here.
- [x] **7. Test, then add the notices:** "No problems found" when there are no findings, always with the `not_checked` sentences, and a clear warning when `partial` is true.
- [x] **8. Run the checks in both folders and commit:** `feat: review findings one by one`

### Task 3: Accept all, undo everything and type a replacement

**Try it:** press "Accept all fixes", untick one check, confirm, then undo everything. **The owner then tries one made-up document with a real API key**, to type a replacement for a party name. The tests use the fake AI.

**Files:** create `AllFixes`, `ChangeText`; extend `SelectedItem`, `ReviewPage` and `client.ts`.
**Produces:** `AllFixes({ checks, findings, saving, onSend(action, ids) })`; `ChangeText({ words, saving, onPreview(text), onConfirm(text) })`.

- [x] **1. Test, then write "Accept all fixes"** in the panel, as in `Review.dc.html`:
  - offered only when a finding has "accept" in `actions`; flags are never in the list or in the request
  - "Which fixes should we make?" gives a tick and a number per check; the fixes of an unticked check are not sent
  - one request with all the IDs. If it is refused, the panel stays open with the message, and names the checks of the `findingIds`
  - Cancel and Escape close it, and the focus returns to the button that opened it
- [x] **2. Test, then write "Undo everything":** asks first, with the same ticks per check, and sends every ticked finding that offers "undo". That includes rejections, typed text and marked flags.
- [x] **3. Test, then write `ChangeText`**, shown only when `actions` has "replace":
  - "Change text" calls the preview and shows the final text, and "Confirm" appears only then
  - changing the text removes the preview and "Confirm", and a late answer for older text is ignored
  - Confirm sends the typed text, and the API's message for an empty or too long text is shown under the box
- [x] **4. Run the checks and commit:** `feat: accept all, undo everything and typed replacements`

### Task 4: Download, and one address for everything

**Try it:** run `npm run build`, stop Vite, open <http://127.0.0.1:8000> and go from upload to a downloaded file that opens in Word. *Blocked cannot be reached with a normal document, so it is covered by tests only.*

**Files:** modify `backend/src/docqa/review/models.py`, `service.py`, `api_positions.py`, `api.py` and tests; create `backend/src/docqa/api_frontend.py`, `backend/tests/test_frontend.py`, `DownloadPage`, `docs/decisions/0007-page-addresses-after-the-hash.md`; update `README.md` and `docs/decisions/README.md`.
**Produces, backend:** `Result` gains `blocks` (as in `Review`, read from the corrected copy), `marks: list[Mark]` with `finding_id`, `paragraph_index`, `start` and `end` in that text, and `safety_checks` with `check` and `status` (`passed`, `failed`, `not_run`). `serve_frontend(app: FastAPI, folder: Path) -> None`, called on the last line of `api.py`.

- [x] **1. Backend tests, then code, for the corrected text.** `blocks` are read from the copy that `service.build` already makes, so nothing is built twice. If that copy could not be made, they are the original's. `marks` has the undecided findings and those to correct in Word, or only the words that failed when blocked, moved by the accepted changes before them in the paragraph. Tests: a longer typed replacement in front, two in one paragraph, an emoji, Blocked.
- [x] **2. Backend tests, then code, for `safety_checks`:** all passed; "Same words" failed and "Checklist again" not run; a file that cannot be built.
- [x] **3. Test, then write `DownloadPage`** as in the three Download screens:
  - **Ready:** "Download Word file", the numbers of fixes and text changes, "Correct these in Word"
  - **Draft:** "Download draft", what is still to decide, and the checks that did not run
  - **Blocked:** no download. "What went wrong" with the message and, when given, the original and the new text. "Undo this fix and check again" when that finding offers "undo"
  - all three: the corrected text, the safety checks and the `not_checked` sentences. The Review page gets "Go to download"
  - the footer about deletion is left out
- [x] **4. Test, then write `serve_frontend`:** `/` gives the built page, while `/health`, `/docs` and an unknown run still answer as before. Without a built page the API works as today. The folder is `frontend/dist`, or `DOCQA_FRONTEND_DIR` when set, which the Docker image will need.
- [x] **5. Update the documents:** the status table and the repository layout in `README.md`, and decision 0007 on the page addresses.
- [x] **6. Go through all three pages with only the keyboard**, and with the longest sample. Write down anything slow or awkward.
- [x] **7. Run the checks in both folders and commit:** `feat: download the corrected document and serve the page from FastAPI`

### Last round: polish

Asked for by the owner on 27 December 2026, as three commits.

- [x] **1. Real text colours.** Each piece from the API also has `colour` (six hex digits or null), `bold` and `italic`, from `review/text_look.py`. Formatting by hand comes first, then the styles, then the defaults. As in Word, bold in both the character style and the paragraph style switches it off. Theme colours are worked out, with their lighter and darker forms. The page draws only six hex digits, and only with a contrast of at least 3 to 1 against white, so ordinary red stays red and yellow does not. No check uses any of this.
- [x] **2. Easier reviewing.** The Review page also has "Check another document" (later replaced by the Home button). After Accept, Reject, Correct in Word or Not a problem it moves to the next undecided item, in the order of the document and then from the start. `LastDecision` says what was saved, with its Undo. After the last decision the item stays. A typed replacement stays too, so that the new text can be read. If the user picks another item while a decision is being saved, the page stays there. Progress bar, teal, blue "Accept all fixes" and our own tab icon.
- [x] **3. Change report.** `ReportPage` uses the review and the result, which already have the decisions from the saved history, each with its person and time. The API only gained `Review.checked_at`. Times are shown in the time zone of the computer that makes the report, and the report names it. On paper the head of a table is repeated on every page and no row is cut in two. On a phone each row becomes a block.

---

## Not in this plan

- The sample document. It came with [the guided tour](guided-tour.md).
- The access code, deletion and asking "is it ready?". They come with the AWS work or later.
- The Docker image, and running these tests on pull requests.
- Showing the whole history, with undone decisions. The API has it. The change report shows the decisions that count now.
- Removing Streamlit.

**The app must not go online after this plan.** There is no access code, and uploaded files are never deleted.

## Problems we hit

- **The first Blocked page marked the wrong place.** It marked the accepted fix, while the word that had changed was further on in the paragraph. The API now compares the copy with what the accepted changes should give, and marks the words that differ.
- **The Download page with 1,200 findings** takes 2.4 to 5.5 seconds, longest when nothing is accepted yet. The page draws in under 0.3. The rest is the server, which prepares the review and builds and checks the copy at the same moment.
- **Awkward with only the keyboard:** in a long document, "Go to download" is one Tab from the top, but the panel with the decisions comes after every highlight. Shift+Tab from the end of the page is the short way, and choosing a check in the checklist moves the focus to the panel.

- **"Accept all" with 1,200 fixes** (400 paragraphs, each with a wrong font and two wrong spaces) takes about 2.5 to 3 seconds in the browser: 2 or more on the server, which tries every fix alone and then together, and 0.1 to 0.4 on the page. On a busy computer it took up to 8.
- Drawing the real fonts did not make that slower: 2.1 to 2.3 seconds, against 2.1 to 2.6 just before. The server needs up to 0.2 seconds more, which is less than the difference between two runs.
- After the last round, on a quiet computer: accept all 1.4 to 2.0 seconds, accept one 0.9, opening the Download page or the change report 1.6 to 2.4.
- **A highlight passed its look on.** Bold, italic and colour of its first words spread over the rest of the highlight. It now has only the font and the size, which it needs for its height.
- `uvicorn --reload` reads every Python file under `backend/` again and again, `.venv` included, and used half a processor core. With `--reload-dir src` it used under 1%.
- The last safety check compares findings by their wording. Documents checked earlier have "11.0 pt", so the comparison accepts both forms. Without that, their downloads would have been blocked.
- Vite allows one development server for each project. To check a change while the owner's is running, serve the built page from a temporary FastAPI on another port.
- The screens were not in the repository when the first draft was written. They arrived the same day and changed the Review panel, not the tasks.
