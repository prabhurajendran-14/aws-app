# Guided tour and Help page: plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task, in one session without subagents. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: the owner's request of 27 December 2026 is the spec, as the owner confirmed the same day. The app itself: [../specs/smart-checklist.md](../specs/smart-checklist.md).
Status: Approved by the owner, 27 December 2026. Built, and its content is approved. Task 4 changed how the tour looks and moves, Task 5 made it work without a name, and Task 6 added the Home button.

**Goal:** someone who has never seen the app understands it in about two minutes, and finds the answer to any later question on one page.

**Architecture:** the server gets two small endpoints. `POST /sample` checks the one sample with its saved AI answers. `GET /help` gives the names and descriptions of the checks, the known limits and the size limits. The tour is one card and a list of 12 steps in `App.tsx`, above the pages, so it survives moving from page to page. The pages only gain `data-tour` names.

**Tech stack:** as today. **No new library.** Tour libraries put a layer over the page, and the user must be able to press the real buttons. What is left is one outline and one card.

## Global constraints

- Work on `feature/guided-tour`. One pull request into `develop`, merged by the owner.
- Do not change any check, fix, safety check, prompt, sample or saved evaluation result. `test_eval.py` passes unchanged. API answers only gain fields.
- Existing colours and wording style, plain English. No real company or people's names in new text: say "the AI provider". The party name in the Help example is made up.
- The access code and "Delete now" are not mentioned.
- The saved answers are used by `POST /sample` only, never by `/check`. The browser sends no file, path or name.
- The tour never saves a decision, and never chooses anything in a form.
- Document text is shown as text. Every control works from the keyboard and has a readable name.
- Before every commit, `ruff check .` and `pytest -q` from `backend/`, and `npm run lint`, `npm test` and `npm run build` from `frontend/`.

## Measured before planning

The sample went through the API with its saved answers, as a US document in Arial 10, with a temporary database.

- 23 findings: 13 fonts, 6 non-breaking spaces and 4 red AI flags (2 defined terms, 1 cross-reference, 1 party name). The other 5 checks passed. None is "not checked".
- Two runs gave the same text and findings, apart from the IDs.
- As uploaded it is Draft. After "Accept all fixes" it is still Draft, with the 4 flags open. With those marked it is Ready, and all three safety checks pass.
- **It never shows Blocked, a placeholder, a spacing fix or a check that did not run.** The tour explains Blocked in words, and the Help page covers the rest.
- `ReplayClient` logs the cost and invented token counts of the recorded run, here $0.001847, although nothing is spent. Task 1 corrects that for the sample.
- The Review page hides every decision button until there is a name, so the tour must cope with an empty name.

## Decisions

- **The sample has its own address with no input.** `/check` stays as it is, so an uploaded file with the same name can never get the saved answers.
- **Each start makes a new run.** The visitor always begins with nothing decided, and never sees another visitor's decisions.
- **The page knows from the server that the AI results are saved ones,** also after a refresh. `RunLog`, the run's report and `Review` gain `saved_ai_answers`, false for older runs.
- **Nothing is filled in on the Upload page.** The step says which choices the sample uses. The approved rule stands: nothing is chosen in advance.
- **Help opens in a new tab,** and the link says so, on the page and for screen readers. The file chosen on the Upload page, the selected item and the tour are not lost.
- **Text that must agree with something else lives in the backend:** the checks and the known limits. There, one test can compare them with `CHECKS` and `docs/known-limits.md`. All other Help text is in the page.
- **The highlight is one CSS rule** for the element with the step's `data-tour` name. It appears when the element does, also when a page is still loading, and it covers nothing.
- **The tour lives in memory, with its place in this browser tab.** A refresh goes on at the same step (changed in Task 5; before, a refresh ended the tour).

## Review focus

Inputs the request implies but does not mention. Each has a test in the task shown.

1. An uploaded file called `engagement_letter_16.docx`: the ordinary check, never the saved answers (Task 1).
2. Help opened with a half-filled Upload form: nothing is lost (Task 2).
3. A visitor without a name: the tour goes on, and the name form is what is highlighted (Task 3).
4. The user leaves the path: "Go to download", the browser's Back, or another document in the middle of the tour (Task 3).
5. The sample or a page does not load: the message is shown, and Skip still works (Task 3).

---

## Small fix, first commit

**Files:** modify `src/components/AllFixes.tsx`, `src/pages/ReviewPage.tsx`, `src/pages/ReviewAll.test.tsx`.
**Interface:** `onSend(action, ids): Promise<ApiError | 'moved' | 'stayed'>`. After `'moved'` the page has already set the focus. After `'stayed'` `AllFixes` puts it on its summary, as today.

- [x] **1. Tests:**
  - after "Accept all fixes" with one flag open, the flag is selected, its heading has the focus, and its place is scrolled to. This replaces the focus check in `accept all sends one request with every fix of the ticked checks`
  - an unticked check: the next open item is one of its fixes
  - the selected item is itself still open: it stays selected
  - nothing is left: the panel says "Everything is decided. Go to download to get your copy.", "Go to download" is a link to `#/download/run-1`, and that sentence has the focus
  - the same sentence appears after a single last decision, where the focus stays on the item, as today
  - another item picked while saving: the page stays there
  - "Undo everything" does not move, as today
- [x] **2. Implement** with the existing `nextOpen` and `select`, using the review that `decide` returns. Run the checks and commit: `fix: go to the next open item after accepting all fixes`

---

### Task 1: The sample, with saved AI answers

**Try it:** rename `.env`, start FastAPI, send `POST /sample` from `/docs`, and open `#/review/<run id>`. The AI findings are there, with the note that they are saved ones.

**Files:** create `backend/src/docqa/sample.py`, `backend/tests/test_sample.py`, `src/components/SampleNote.tsx`, `docs/decisions/0008-tour-uses-saved-ai-answers.md`; modify `models.py`, `run_logging.py`, `storage.py`, `review/models.py`, `review/service.py`, `api.py`, the Review, Download and Report pages, `client.ts`, `types/api.ts`, `test-api.ts`, `vite.config.ts` (pass on `/sample`).

**Produces:**

```python
# sample.py
class FreeReplay(ReplayClient): ...                # record() does nothing: no calls, tokens or cost in the log
DOCUMENT, SAVED_ANSWERS: Path                      # the two files
def check_sample(settings: Settings) -> tuple[str, bytes]   # run ID, and the file, for OriginalStore.save
# api.py
POST /sample -> {"run_id": str}                    # no parameters and no body
```

```ts
openSample(): Promise<string>                      // run ID. Time limit 30 seconds
SampleNote({ review })                             // nothing for any other document
```

- [x] **1. Backend tests, then code:**
  - `POST /sample` without an API key, and with a client that fails when it is used: 23 findings, `partial` is false, US and Arial 10, `saved_ai_answers` is true
  - twice gives two run IDs, and the same findings apart from the IDs. A decision on one leaves the other undecided
  - the run log has `calls`, `input_tokens` and `cost_usd` 0, and `saved_ai_answers` true
  - a file name, path or extra field in the request changes nothing
  - `engagement_letter_16.docx` through `/check`: the given client is used, and without one the AI checks are "not checked". `saved_ai_answers` is false both times
  - `/check` with another file, straight after `/sample`: the same, so nothing is left over from the sample
  - a run saved before this change opens, with `saved_ai_answers` false
  - accept all, then "The Client" typed over "The Customer": the result has no problems. Both sample files are unchanged afterwards
  - the sample file is missing: 500 with the usual plain sentence, and no run is saved. `check_sample` therefore reads the file before it checks anything
- [x] **2. Page tests, then code:** the Review, Download and Report pages say "This is the sample document. Its AI results are saved ones from an earlier check, so nothing was sent to the AI." The report prints it too. Any other document has no note.
- [x] **3. Documents.** Decision 0008: why the sample has its own address, why the answers are saved ones, and what that costs (they do not change when a prompt does; two data files must be in the Docker image; each start keeps one more small file until deletion exists). Add the two files to `docs/deployment/README.md`, the endpoint and the status to `README.md`, and "The sample's AI results are saved ones" to `known-limits.md`. In `backend-audit.md`, note that `ReplayClient` now stays.
- [x] **4. Run the checks in both folders and commit:** `feat: open the sample document with saved AI answers`

### Task 2: The Help page

**Try it:** open Help from each page. Stop FastAPI and refresh it: only the checks and the known limits are missing, with a message.

**Files:** create `backend/src/docqa/review/help.py`, `backend/tests/test_help.py`, `src/pages/HelpPage.tsx`, `src/pages/HelpPage.test.tsx`, `src/components/HelpLink.tsx`, `src/lib/help.ts` (the fixed text); modify `api.py`, `lib/address.ts`, `App.tsx`, `Opening.tsx`, the four pages, `client.ts`, `types/api.ts`, `vite.config.ts` (pass on `/help`).

**Produces:**

```python
class CheckHelp(BaseModel):
    skill: str; name: str; by_ai: bool             # from CHECKS and LLM_SKILLS, never typed again
    finds: str; example: str; example_fixed: str | None
    in_app: Literal["fix", "type", "word"]         # we correct it, you type it, or you correct it in Word
class KnownLimit(BaseModel): title: str; text: str
class Help(BaseModel): checks: list[CheckHelp]; known_limits: list[KnownLimit]; max_file_mb: float; max_paragraphs: int
def help_page(limits: Limits) -> Help              # GET /help
```

```ts
getHelp(): Promise<Help>
HELP_ADDRESS = '#/help'
HelpLink()                                         // "Help (opens in a new tab)", all of it visible
```

**The checks:**

| Check | What it finds | Example (`°` is a non-breaking space, `·` a space) | In the app | AI |
|---|---|---|---|---|
| Non-breaking spaces | Words that belong on one line, such as a number and its unit, "Section" and its number, or a day and its month, with an ordinary space between them | `within·30·days` becomes `within·30°days` | Fix | No |
| Spacing | The wrong number of spaces. US documents have two after a full stop, colon or question mark, other documents have one | `Fees·are·due.·Interest·is·added.` becomes `Fees·are·due.··Interest·is·added.` | Fix | No |
| Placeholders | Text that still has to be filled in: `[INSERT …]`, `[ ]`, `[●]`, TBC, TBA, TBD or XX | Fees start on [INSERT DATE]. | In Word | No |
| Font and size | Body text that is not in the font and size you chose | A paragraph in Calibri 11 when you chose Arial 10 | Fix | No |
| Heading styles | A short bold line that looks like a heading but has no Heading style, so Word leaves it out of the table of contents | "Fees and Payment" as ordinary bold text | In Word | No |
| Clause numbers | Numbers of main headings that skip, repeat or go back | 1. Fees, 2. Term, 4. Notices | In Word | No |
| Tracked changes and comments | Tracked insertions and deletions, comments and highlighting left in the text | A comment that says "check this date" | In Word | No |
| Defined terms | A defined term with other capitals, or another word for the same party or thing | "the Supplier" is defined, and later it says "the Vendor" | Type | Yes |
| Cross-references | A reference to a clause that does not exist, or that is about something else | "See clause 9" when the last clause is 7 | Type | Yes |
| Party names | A party's full name written in another way | "Example Holdings Limited", and later "Example Holdings Ltd" | Type | Yes |

- [x] **1. Backend tests, then code:**
  - **every check in `CHECKS` has a Help entry, no entry is left over, and the order is the same.** A second test adds a made-up check to `CHECKS` and expects the first comparison to fail
  - the two examples about spaces go through the real `suggest` functions, and the result is `example_fixed`. The placeholder example is found by its check
  - `in_app` is `type` exactly for `LLM_SKILLS`, and `fix` exactly for the two space checks and the font
  - the title and first paragraph of every limit under "For people who check documents" in `docs/known-limits.md` are the same as in `KNOWN_LIMITS`, in the same order
  - the size and paragraph limits are those of the settings
- [x] **2. Page tests, then code.** Sections in this order, with a list of buttons at the top that move to them (a link after the `#` would change the page):
  1. **What the app is for**, and how a document goes through it
  2. **The checks**, as above, with visible spaces
  3. **What you can do**: every action in the coverage table, and what it does to the Word file
  4. **Colours, lines and marks**: a real sample of each, with the same classes as the document
  5. **Ready, Draft and Blocked**, and the three safety checks
  6. **Files and limits**: `.docx`, the size, the paragraphs, and what the server refuses
  7. **Messages** and what to do about them
  8. **What is not checked**, and the other known limits
  - tests: each section has its heading; a check that uses AI says so; `<b>x</b>` in an answer is shown as text; without an answer from the server the message stands in sections 2, 6 and 8, and the rest is there
- [x] **3. Test, then add `HelpLink`** to the Upload, Review, Download and Report pages and to `Opening`, which is also shown when a page cannot be opened. It has `target="_blank"`, and it is not printed. `#/help` opens the page, and `#/help/x` is the Upload page, as for any unknown address.
- [x] **4. Update `README.md`, run the checks in both folders and commit:** `feat: a Help page that covers every check, mark and message`

### Task 3: The tour

**Try it:** press "Take the tour" without an API key. Go through all 12 steps with the mouse, again with only the keyboard, and again at 360 x 640. Accept something on the way. Time it.

**Files:** create `src/lib/tour.ts`, `src/components/TourCard.tsx`, `src/components/TourButton.tsx`, `src/pages/Tour.test.tsx`; modify `App.tsx`, `index.css`, the pages and components that get a `data-tour` name, `UploadPage.tsx`, `HelpPage.tsx`.

**Produces:**

```ts
type Step = { page: 'upload' | 'review' | 'download' | 'report'; target: string; title: string; text: string }
STEPS: Step[]                                      // lib/tour.ts, the table below
stepOn(at: number, page: Page['name']): number     // at, or the first step of this page; -1 on the Help page
TourButton({ onStart: (runId: string) => void })
TourCard({ step, number, onMove: (steps: 1 | -1) => void, onEnd: () => void })
```

**Tasks 4, 5 and 6 replaced part of this:** the parts and texts of several steps, the place of the card, Skip, what Finish does, the name, and what a refresh does. The table has the texts for a sample without decisions. The others are in Task 5 and in `lib/tour.ts`.

**The steps:**

| # | Page | `data-tour` | Title | Text |
|---|---|---|---|---|
| 1 | Upload | `purpose`, the heading | Check before it goes out | This app finds style and consistency problems in a Word document and helps you correct them. Small mistakes are easy to miss when you check by hand. |
| 2 | Upload | `choices`, the document type and the font | Two choices | The document type sets the spacing rules, and the font is what the text is checked against. The sample is checked as US with Arial 10. |
| 3 | Review | `checklist`, its lines | What was checked | Each line is one check, with the number of items left to decide. Choose a line to go to its first open item, so that nothing is forgotten. |
| 4 | Review | `marks`, one blue and one red mark in the text | Blue and red | Blue is something the app can fix, with a blue line for a wrong font or size. Red needs your judgement, so spend your time there. |
| 5 | Review | `last-decision` with its Undo, and `buttons`: Accept, Reject, Previous, Next | Decide one at a time | Press Accept to try it. An Undo then appears, so you can always go back. |
| 6 | Review | `red-buttons`, of a selected red item | Red items are yours | This red item is selected for you, but not decided. Type other words with Change text, or press Correct in Word or Not a problem, because only you know what is meant. |
| 7 | Review | `all-fixes` | Many fixes at once | Accept all fixes asks first and leaves the red items alone. After that, Undo everything takes them all back. |
| 8 | Download | `safety` | The new copy is checked | Three safety checks compare the new copy with your original and run the rule checks again. They catch a change that nobody approved. |
| 9 | Download | `result`, the word and its sentence | Ready, Draft or Blocked | Ready means that everything is decided, Draft that something is open or was not checked, and Blocked that a safety check failed and there is no download. You cannot see Blocked in this sample, because nothing in it fails. |
| 10 | Download | `download`, the button and Change report | Your copy and its report | You download a new Word file, and your original is never changed. Change report opens a list of every decision, to keep with the file. |
| 11 | Report | `decisions` | Who decided what | Your decisions are listed here, with the person and the time, and you have made none yet. You can print the report or save it as a PDF, for when someone asks what was changed. |
| 12 | Report | `not-checked` | What the app does not do | Tables, headers, footers and footnotes are not checked, so read those yourself. The Help page lists every other limit. |

**Rules:**

- "Take the tour" calls `openSample`, then goes to `#/` with step 1. While it waits it says "Opening the sample…" and cannot be pressed twice.
- The card is last in the page, so Shift+Tab from it reaches the decision buttons. It has the title, the text, "3 of 12", Back (not on step 1), Next ("Finish" on step 12) and Skip. Skip is always there, and Escape inside the card does the same.
- Next and Back go to the step's page and move the focus to the card's title. `App` works the shown step out from the address, so there is no moment with the wrong step.
- When a page opens it puts the focus on its own title. It does not do so while the focus is in the tour card.
- The card is fixed at the bottom, on the side away from the highlighted part. If it covers less of that part at the top, such as with the panel on a phone, it is there. On a laptop it is 360 pixels wide, on a phone as wide as the window, and never a layer over the page.
- A part taller than the window is scrolled to its start, any other to the middle, once for each step. On a phone every part is scrolled to its start.
- If the part is not there, the card has no highlight and adds "You cannot see this part right now." Next works. It is highlighted as soon as it appears.
- If the user goes to another page of the same document, the tour shows the first step of that page. If they come back without using the card, it shows the step they left. If they open another document, it ends.
- Skip and Finish leave the user on the same page, with the focus on its title.
- The name typed on the Upload page is remembered when the field loses the focus, not only when the form is sent. An empty field does not wipe a remembered name.

- [x] **1. Test, then write `lib/tour.ts`:** at most 12 steps; at most two sentences each; the pages come in the order upload, review, download, report; `stepOn` as described.
- [x] **2. Test, then write the card, the button and the state in `App`**, with the whole app and a replaced API:
  - from step 1 to 12 with Next, through all four pages, "1 of 12" to "12 of 12", and back again
  - **every step finds its target** on the page of a sample review. This test fails when a `data-tour` name is renamed or removed
  - the whole tour sends no decision: the only `POST` is `/sample`
  - with the tour open, Accept saves a decision and the tour stays at its step
  - only the keyboard: Enter on Next, Escape to end, and the focus as in the rules
  - without a name: step 5 highlights the panel with the name form, and step 7 says that the part cannot be seen
  - "Go to download" on step 5 leads to step 8, the browser's Back to step 5 again, and another document ends the tour
  - `/sample` fails: its message is shown, and the button works again. The review fails to load: Next, Back and Skip still work
  - **Skip on each of the four pages, and leaving for another page:** the card and the outline are gone, and the page's own buttons still work: a decision is saved, the download link is there, and a form on the Upload page is sent
  - **a file uploaded during the tour and after it** goes to `/check` and never to `/sample`, and its page has no note about saved results. On the server, `/check` straight after `/sample` uses the ordinary client (Task 1)
  - the Help page starts the tour at step 1 on the Upload page
  - the card is not printed with the report
- [x] **3. Try it for real** as in "Try it". jsdom draws nothing, so only this shows whether the card covers its target. Write down what was awkward and the time it took.
- [x] **4. Update `README.md` and the files table of `react-frontend.md`, run the checks in both folders and commit:** `feat: a guided tour with the sample document`

### Task 4: How the tour looks and moves

Asked for by the owner on 27 December 2026, after trying Task 3. One commit, tests first, no new library.

**Files:** create `src/lib/spotlight.ts` (where the ring and the card go), `src/lib/useSpotlight.ts` (follows the part, frame by frame), `src/components/Spotlight.tsx` (the dimmed page with the ring); modify `TourCard`, `App`, the pages and components with a `data-tour` name, `index.css`, `test-setup.ts`.

**Rules:**

- The page is dimmed softly, except for the part and 8 pixels around it, with a blue ring. A thin white edge keeps the ring clear on the dark header. It takes no clicks, so the real buttons work.
- The card is a Popover of `radix-ui`, with an arrow. It is on the right, left, below or above, the first of these with room. Below 768 pixels it is only below or above. It keeps its side while there is room.
- The card never covers the part. When a part is too tall to leave room for the card, such as a long list of decisions, only its start is highlighted.
- Step 4 takes the blue and the red mark that are nearest to each other, and rather two that are alone on one line. A mark over two lines gets a ring for each line.
- Steps 5 and 6 select an item, see Task 5. The tour never decides, and the focus stays in the card.
- The ring, the card and the page move together in 250 ms. The page scrolls only when it must. With "reduce motion" all three are there at once.
- When the user scrolls the part out of sight, the dimming is lifted until it is back. When the part does not exist, the card stays where it is, without an arrow, and after 0.4 seconds it says "You cannot see this part right now."
- Escape and the X close the tour, and the page stays where it is. Escape works on the whole page, but first closes an open question of "Accept all fixes".
- The left and right arrow keys go back and forward on the whole page, except in a field or a choice, or together with Alt, Ctrl, Shift or Cmd. The right arrow does not finish the tour.
- Finish goes to the Upload page with "Tour finished. Now try your own document." and the focus on its title. The message is read with the title, and is gone after leaving the page.
- A Popover keeps Tab inside. The card does not, because the page must stay within reach.

- [x] **1. Test, then write `spotlight.ts`:** the side with room, the arrow, which marks, the rings, the glide of the page.
- [x] **2. Test, then change the card and the pages:** what each step points at, step 6 and Back, arrow keys, Tab, Escape, the X, Finish, with and without movement.
- [x] **3. Measure in a real browser** at 1440 x 900, 1280 x 720 and 390 x 844, all 12 steps, with nothing decided and with all fixes accepted.
- [x] **4. Update this plan, run the checks and commit:** `feat: a spotlight and a card beside each part of the tour`

### Task 5: The tour without a name, and in every state of the sample

Asked for by the owner on 27 December 2026: without a name, steps 5 to 7 showed the name box. One commit, tests first.

**Files:** create `src/lib/storage.ts`, `src/test-tour.tsx`, `src/pages/TourWords.test.tsx`; modify `lib/tour.ts`, `lib/reviewer.ts`, `lib/spotlight.ts`, `lib/useSpotlight.ts`, `App`, the Upload, Review and Download pages, `LastDecision`, `SelectedItem`, `HighlightedText`, `lib/help.ts`.

**Rules:**

- **Name:** the sample, and only the sample, is reviewed as "Tour guest" when no name is saved. The API says which document is the sample. The guest's name is never remembered, and an own document still needs a real name.
- **Refresh:** the tour goes on at the same step. Its place is in `sessionStorage`, which is for one browser tab, and is removed by Finish, by closing, and by opening another document. When the browser refuses storage, the tour works without it.
- **Choices:** the Upload page shows US and Arial 10 during the tour. The user can try the others. When the tour ends, what the user had chosen before is back, or nothing.
- **Items:** step 5 selects an open blue item, or else a decided one with its Undo. Step 6 selects an open Defined terms item, or another open red one, or a decided one with its Undo.
- **Undo:** after a decision at step 5 the line about it is highlighted too. That line now stays in view when the panel scrolls, also outside the tour, because on a phone it was too far from the buttons.
- **Words:** steps 3 to 7 and 11 have several texts. The one that is shown depends on the buttons, marks or words that are in the highlighted part now, and it changes with them, before the browser draws the step.
- **In view:** when a highlighted part changes, grows, or the page moves on to another item, it is brought into view again. When the user scrolls it away, it is not.

- [x] **1. Test, then code:** the name, the refresh, the choices, which item is selected.
- [x] **2. The test of all steps** (`TourWords.test.tsx`): it reads the names of the buttons in each text, and looks for exactly these in the highlighted part. It runs with a name, without one, from Help without one, after Accept all, after every red item, after everything, and after a refresh at every step. What a text says about colours, decisions and the result must be true as well.
- [x] **3. The same in a real browser** with a fresh profile, at 1440 x 900 and 390 x 844. A button counts only when nothing covers it and the ring is around it.
- [x] **4. Update the Help page and the documents, run the checks and commit:** `fix: the tour works without a name and says what is on the screen`

### Task 6: One way home

Asked for by the owner on 27 December 2026. One commit, tests first.

**Files:** create `src/lib/home.ts`, `components/HomeLink.tsx`, `components/TourClosed.tsx`, `pages/Home.test.tsx`; modify `App`, all five pages, `Opening`, `TourCard`, `lib/spotlight.ts`, `lib/help.ts`.

**Rules:**

- **Where:** a "Home" button with a house at the top left of the Review, Download, Change report and Help pages, and of the loading and error pages, which now have the same blue header. It is 108 x 44 pixels. It replaces "Check another document", and "Check a document" on the Help page.
- **What it does:** it goes to the Upload page in the same tab, and the focus goes to the title there. With Ctrl or Cmd it opens a new tab, and the tour here goes on.
- **During the tour** it stays in its corner while the page scrolls, above the dimmed page. The card and the highlighted parts stay below the first 70 pixels of the window, and so does the checklist on a wide screen. The Upload page has the button only during the tour, in place of the name of the app.
- **Home ends the tour** without a message. The kept place is gone, so neither a refresh nor the browser's Back brings the tour back.
- **The X and Escape** leave the user on the page, with "Tour closed. Carry on here, or go to Home." On the Upload page, which is home, it is only "Tour closed." It goes away at the next click, or when the page changes. It is added to a live region that is always there, so that screen readers read it out.
- **Finish** is as before.

- [x] **1. Test, then code** (`Home.test.tsx`): the button on every page, Home and closing at each of the 12 steps, the message.
- [x] **2. The same in a real browser** with a fresh profile, at 1440 x 900 and 390 x 844: Home at each step before and after scrolling, closing at each step, and all states of Task 5 again with the check that nothing covers Home.
- [x] **3. Update the Help page and this plan, run the checks and commit:** `feat: a Home button on every page, also during the tour`

---

## Coverage

Every button, check, colour, mark, result, message and page, found by reading the code. **T3** is tour step 3. **H2** is section 2 of the Help page. Rows marked "both" are in the two.

### Pages and links

| Item | Where | Explained in |
|---|---|---|
| Upload page | `UploadPage` | Both: T1, T2, H1 |
| Review page, with file name, type, font and "Reviewing as" | `ReviewPage` | Both: T3 to T7, H1 |
| Download page | `DownloadPage` | Both: T8 to T10, H1 |
| Change report: Summary, Decisions, Still open, Not checked | `ReportPage` | Both: T10 to T12, H1 |
| Help page, and the Help link | new | Both: T12, H1 |
| Loading page: "Opening your document…", "Making the new copy and checking it…", "Making the report…" | `Opening` | Help: H7 |
| Home, on every page except Upload, and there too during the tour | `HomeLink` | Help: H1, H3. The message after the tour names it too |
| Back to review, Back to download | page headers | Help: H3 |
| Go to download | `ReviewPage`, and `AllFixes` after the small fix | Help: H3 |

### Buttons, fields and choices

| Item | Where | Explained in |
|---|---|---|
| Your name | `UploadPage` | Both: T2, H3 |
| Document type: US, or European, financial or marketing | `UploadPage` | Both: T2, H3 |
| Body font: Arial 10, Times 12, Calibri 11 | `UploadPage` | Both: T2, H3 |
| Word document, choose or drop a file | `UploadPage` | Help: H6 |
| Check document | `UploadPage` | Help: H3 |
| "What we fix" example: Before, After, Fix, Flag | `ExamplePage` | Help: H4 |
| Take the tour; Next, Back, the X, Escape, Finish; Tour guest | `TourButton`, `TourCard`, `lib/reviewer` | Help: H1. The card explains itself |
| A line of the checklist | `Checklist` | Both: T3, H3 |
| A highlight or blue line in the text, to select an item | `HighlightedText`, `FindingsInText` | Both: T4, H3 |
| Accept, Reject | `SelectedItem` | Both: T5, H3 |
| Undo in the item, and Undo beside the last decision | `SelectedItem`, `LastDecision` | Both: T5, H3 |
| Previous, Next | `SelectedItem` | Both: T5, H3 |
| Change it to, Change text | `ChangeText` | Both: T6, H3 |
| "The document will say", Confirm | `ChangeText` | Help: H3 |
| Correct in Word, Not a problem | `SelectedItem` | Both: T6, H3 |
| Accept all fixes, Undo everything | `AllFixes` | Both: T7, H3 |
| A tick for each check, "Accept 3 fixes", "Undo 2 decisions", Cancel, Escape | `AllFixes` | Help: H3 |
| Save name, for someone who opened a link | `NameForm` | Help: H3 |
| Download Word file, Download draft | `DownloadPage` | Both: T10, H3 |
| Change report | `DownloadPage` | Both: T10, H3 |
| Undo this fix and check again | `DownloadPage` | Help: H5 |
| Print or save as PDF | `ReportPage` | Both: T11, H3 |

### Checks

| Item | Where | Explained in |
|---|---|---|
| All ten checks by name | `CHECKS` | Help: H2 |
| Font and size, as the blue line | | Both: T4, H2 |
| Defined terms, as the example of a red item | | Both: T6, H2 |
| "3 left", "Done", Passed, Not checked | `Checklist` | "left" both: T3, H4. The others Help: H4 |

### Colours, lines and marks

| Item | Where | Explained in |
|---|---|---|
| Blue highlight: a fix to decide | `HighlightedText`, `MarkedText` | Both: T4, H4 |
| Red highlight with a thick red underline: you decide | the same | Both: T4, H4 |
| Blue line beside a paragraph: wrong font or size | `FindingsInText`, `DownloadPage` | Both: T4, H4 |
| Pale blue line: the font is fixed. No line: the font fix was rejected | `FindingsInText` | Help: H4 |
| Thin teal underline: fixed, or text you typed | `HighlightedText` | Help: H4 |
| Red underline without a highlight: to correct in Word | `HighlightedText`, `MarkedText` | Help: H4 |
| Dotted grey underline: not a problem | `HighlightedText` | Help: H4 |
| No mark any more: a rejected fix | `HighlightedText` | Help: H4 |
| Dark ring: the selected item. Dark outline: where the keyboard is | `HighlightedText`, `index.css` | Help: H4 |
| Solid red with white text: what a safety check refused | `MarkedText` | Help: H4, H5 |
| `·` a space and `°` a non-breaking space, blue in a fix, red in a flag | `VisibleSpaces` | Help: H4 |
| Pale blue and solid blue in the example on the Upload page | `ExamplePage` | Help: H4 |
| Text in its own font, size, colour, bold and italic. No underlines, and pale text in the normal colour | `lib/fonts` | Help: H4, H8 |
| Progress bar, "5 of 23 decided" | `ReviewPage` | Help: H4 |
| Teal, dark grey and red page header: Ready, Draft and Blocked | `DownloadPage` | Both: T9, H5 |
| Paler buttons: something is being saved, or nothing is ticked | `button` | Help: H4 |
| Dimmed page and ring during the tour | `Spotlight` | Tour: it shows itself |

### Results and safety checks

| Item | Where | Explained in |
|---|---|---|
| Ready, Draft, Blocked | `lib/result` | Both: T9, H5 |
| The sentence below the result, such as "We made 19 fixes. 4 items still need a decision" | `lib/result` | Help: H5 |
| Same words, Same document, Checklist again | `DownloadPage` | As a group both: T8, H5. Each one Help: H5 |
| Passed, Failed, Not run | `DownloadPage` | Help: H5 |
| Still to decide, Correct these in Word, Not checked, What went wrong | `DownloadPage` | Help: H5 |
| The words of a decision: Accepted, Rejected, To correct in Word, Not a problem, Changed to, Text changed, Not changed | `lib/findings`, `ReportPage` | Help: H3 |

### Messages

All in H7, unless another section is named. The tour explains none of them, except "Not checked" (T12).

| Group | Messages | Where |
|---|---|---|
| Before sending | "Choose a Word document to upload.", "Enter your name.", the browser's own message for a missing choice | `UploadPage`, `NameForm`, `api_errors` |
| Notes on the Upload page | Made-up documents only and files that stay; "Choose a type and font to see the difference" | `UploadPage`, `ExamplePage` |
| File refused, also in H6 | "Only .docx files are accepted", "File is … MB; the limit is 10 MB.", "Document has … paragraphs; the limit is 2000.", "This is not a valid .docx file.", "The .docx file could not be read." | `guardrails`, `pipeline` |
| Waiting | "Checking your document… Keep this page open.", "Saving…", "Undoing the fix and checking the new copy…", "Opening the sample…" | the pages |
| No answer | "The server did not answer.", "This is taking too long.", "Something went wrong on the server. Try again." | `client`, `api_errors` |
| A document that cannot be opened | "Run not found.", "This document cannot be reviewed, because it was refused or was checked before fixes could be approved." | `api_errors`, `service` |
| A decision that was refused | "Someone else changed this document at the same moment.", "This has already been decided.", "There is no decision to undo.", "Another accepted change covers the same text.", "This is about: … Nothing was saved.", "This finding is not part of this document.", "This action is not possible for this finding." | `service`, `api_errors`, `AllFixes` |
| Requests that the page never sends (wrong or missing fields) | One general line: "The request was not complete. Refresh the page and try again." | `api_errors`, `review/models` |
| Typed text | Cannot be empty, at most 500 characters, one line of ordinary text, the same text as before, contains a placeholder, a space outside the words would be wrong, would remove all the text of a link | `typed_text`, `word_text` |
| Notes about an item | "We can fix this", "You decide", "2 other paragraphs have the same problem.", "The exact words were not found, so the whole paragraph is highlighted.", "You accepted another change to the same text.", "Found by AI, so please check it.", "The AI was not sure." | `SelectedItem` |
| The problem and advice of an item | Written by each check. H2 explains the check, and the item gives the advice | `skills/` |
| Why something stays red, or cannot be typed over | Tracked changes; filled in by Word; text box; moved text; content control; another part the app cannot change; tab, line break or special hyphen; words not in one piece; words more than once in the paragraph | `font_fix`, `word_text`, `typed_text` |
| Why a fix is not offered (safety, very rare) | "The text is no longer exactly where it was found.", "The app has no exact correction for this.", "The app found no text in the wrong font here.", "The suggested change is not only a change of spaces.", "The text after the change is not what was expected.", "The change would affect the formatting of other text.", "The text is no longer at this place." | `safety`, `word_text` |
| The state of the document | "No problems found", "Some checks did not run…", "Everything is decided", "4 blue fixes are left…", "Every blue fix has a decision.", "The blue fixes that are left overlap a change you accepted.", "There are no blue fixes…", "Red items are not included.", "This includes rejected fixes, typed text and the red items you decided." | `ReviewPage`, `AllFixes` |
| Notes above the text | "Click a highlight or a blue line…", "This view shows the text, not the exact page layout.", the notes on the Download page | `ReviewPage`, `DownloadPage` |
| Not shown | "Table: not checked", "Part of the document: not shown" | `Paper` |
| Not checked, in H8 | Tables, headers, footers and footnotes, headings, fonts that could not be read | `display` |
| AI checks that did not run | Not connected, did not answer, did not accept the key, more requests than the limit, an answer that could not be used, an unexpected error | `display` |
| Blocked, in H5 | "The download is blocked…", "The file could not be built.", "The corrected file does not open.", the number of paragraphs or tables, another part of the file, the formatting of a paragraph, "A table has changed.", "This fix changed more than spaces.", "The text is not what the accepted changes give.", "The fix is still needed", "There is a new problem", "No accepted change explains this.", "There are 2 more problems." | `safety`, `service`, `DownloadPage` |
| Report | "No decisions have been made.", "Nothing is open.", the line on spaces and time zone | `ReportPage` |
| The sample | "This is the sample document. Its AI results are saved ones…" | new |

**Not explained, because nobody sees them on the page:** the messages of the Streamlit app, of the older `/review-queue` endpoints and of the scripts; "File not found."; and the sentence for a run without a document type, which the page cannot make.

## Not in this plan

- The access code, deletion, and anything on AWS.
- Starting the tour by itself on a first visit, going on with it in another tab or on another day, and other languages.
- A second sample, or a sample that shows Blocked.
- Naming content controls in the "Not checked" list, and reporting text that was moved or reformatted with tracked changes. They come next, in a small pull request of their own.

## Answers from the owner

Given on 27 December 2026, when approving this plan.

1. **The request is the spec.** No separate file.
2. **Help opens in a new tab,** and the link says so, also for screen readers.
3. **The two gaps** (block content controls, and moved or reformatted text) get a small pull request of their own after this one. Until then they are limits, marked as planned next.
4. **How it is built:** in one session, without subagents.

The owner also asked for these:

- `known-limits.md` marks the reasons and "Next" lines that no earlier document has.
- The tour says that Blocked cannot be seen in this sample.
- Tests that leaving or skipping the tour keeps the page usable, and that an uploaded file never uses the saved AI answers.

## Problems we hit

- **On a phone the card covered half of the decision panel** at steps 5 and 6. Only a real browser showed it, because jsdom draws nothing. The card now goes to the end of the window where it covers less of the part.
- **Tried in a real browser,** a headless Chrome with the built page, a temporary database and no API key, at 1366 x 768 and 360 x 640. On the laptop the card covers no more than 1% of any part. On the phone it covers the lower end of the four parts that are taller than the free space (steps 2, 3, 4 and 9). The page can be scrolled there.
- **With only the keyboard,** the tour works from start to end. The tour button is the second Tab stop on the Upload page, and "Accept" is five Shift+Tabs from the card.
- **On a phone, Accept is below the start of the decision panel** at step 5, so the panel must be scrolled to reach it. That was so before the tour.
- The sample opens in under half a second.
- The full test suites are too much for this computer all at once: seven parts side by side made tests run into their time limits. Three backend parts, then the page, take one to two minutes.
- **Not tried:** a real phone, a screen reader, and other browsers.

The points above are about Task 3. In Task 4:

- **Measured in headless Chrome:** in all 72 views (12 steps, three sizes, two states) the card covered nothing and was fully in the window with its arrow, as long as the part was in sight. The ring, the card and the page each took between 0.2 and 0.25 seconds with places in between, and none with "reduce motion". While scrolling, the ring was never off by a pixel.
- **What only the browser showed:** a ring around a wrapped mark also held words that are not marked; the arrow pointed between the two marks; the page jumped from step 4 to 5 instead of gliding; and after "Accept all fixes" the whole page stayed dimmed, because the panel had moved to the next item. All four are fixed.
- **On a phone, after deciding the item of step 6,** the card stays where it was and covers the start of the next item until Next is pressed or the tour is closed.
- **The Popover adds an empty Tab stop** at the start and the end of the page while the tour is open. It comes with the library.

In Task 5:

- **All earlier tests of the whole tour had a name saved,** and so had the browser runs. The one test without a name expected the name box. That is why nobody saw how bad it was.
- **What the new tests found:** the old page stayed on the screen next to the new one, because two parts had the same React key; the words of a step were wrong for one frame; the question of "Accept all fixes" made its part taller than the window, and on a phone the part was out of sight afterwards.
- **A file chosen before the tour is gone when the tour leaves the Upload page.** Browsers do not let a page put it back. The document type and the font do come back.

In Task 6:

- **A plain link to the Upload page would have started the tour again,** because its first step is on that page. Home ends the tour first.
- **The click that closes the tour must not remove the message,** and the click on Home in the message must not remove the link before it is followed. The page listens before the click arrives, and removes the message after it.
