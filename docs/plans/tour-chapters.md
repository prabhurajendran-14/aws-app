# Chapters for the guided tour: plan

Spec: the owner's request of 28 December 2026. The tour as it is now: [guided-tour.md](guided-tour.md).
Status: Built. Approved by the owner, 28 December 2026, with four changes: the line about made-up documents on step 4, the measured times, which the owner sent the same day, the whole card on the screen at every size with Next always visible (otherwise the answers of step 4 open when their question is pressed), and exactly the old behaviour and words for the old steps.

**Goal:** a visitor sees at once what the app does, can jump to the part they want, and finds the answer to a common worry where it comes up.

## Rules

- At most 15 steps: the 12 of today with their words unchanged, a welcome, one step about the visitor's own file, and a recap.
- Kept as they are: the clickable page, the keyboard, Home, Escape, the X, the refresh, Tour guest, and that the tour decides nothing and never opens by itself.
- No new library. No change in `backend/`, the prompts, `infra/` or the workflows.
- Every fact comes from the code or a real measurement. A test compares the numbers with `backend/config.yaml`.

## The steps

"Same" means that the words of today stay. Steps 5 to 9 and 13 also keep their other texts, for example for after "Accept all fixes".

| # | Chapter | Highlighted | Title | Text |
|---|---|---|---|---|
| 1 | none | the heading, `purpose` | Welcome | You upload a Word document, the app marks what looks wrong, and you decide what changes. Press Next to see everything, or go to a chapter. |
| 2 | 1 Upload | `purpose` | Check before it goes out | Same |
| 3 | 1 Upload | `choices` | Two choices | Same |
| 4 | 1 Upload | the file field, `file` (new) | Your own document | After the tour, choose your file here. The sample needs none. Then, on its own line: This is a proof of concept, so please use only made-up documents. |
| 5 | 2 Review | `checklist` | What was checked | Same |
| 6 | 2 Review | `marks` | Blue and red | Same |
| 7 | 2 Review | `last-decision`, `buttons` | Decide one at a time | Same |
| 8 | 2 Review | `red-buttons` | Red items are yours | Same |
| 9 | 2 Review | `all-fixes` | Many fixes at once | Same |
| 10 | 3 Download | `safety` | The new copy is checked | Same |
| 11 | 3 Download | `result` | Ready, Draft or Blocked | Same |
| 12 | 3 Download | `download` | Your copy and its report | Same |
| 13 | 4 Change report | `decisions` | Who decided what | Same |
| 14 | 4 Change report | `not-checked` | What the app does not do | Same |
| 15 | none | the summary of the report, `summary` (new) | In short | Three points, below |

**The chapters on step 1:** Upload: your choices and your file. Review: decide on each problem. Download: get your new copy. Change report: see who decided what.

**The three points on step 15:**

1. The app marks the problems, and you decide on each one.
2. You get a new Word file, and your original is never changed.
3. Some parts are not checked, such as tables and footnotes, so read those yourself.

**In plain words:**

| Step | Words |
|---|---|
| 5 | **Non-breaking space:** a space that keeps two words on the same line, such as "3 May". |
| 5 | **Cross-reference:** words that point to another part of the document, such as "section 8". |
| 8 | **Defined term:** a word to which the document gives one fixed meaning, such as "Client". |

The checklist of step 5 is the first place where all three can be read. "Defined term" waits for step 8, because an item of that check is on the screen there. All examples are in the sample.

**Common worries:**

| Step | Question | Answer | Where it comes from |
|---|---|---|---|
| 4 | Which files can I use? | Word files that end in .docx, with at most 10 MB and 2,000 paragraphs. The three AI checks run up to 420 paragraphs. | `limits` in `config.yaml`, `guardrails.py`. 420 is `max_paragraphs_per_fetch` x (`max_tool_turns` - 1) in `config.py` |
| 4 | How long does a check take? | In our tests, 20 paragraphs took about 6 seconds and 400 took about 17. After 5 minutes the app asks the AI nothing more and shows what it has. | Measured on AWS, see below. `max_seconds_per_document` in `config.yaml` |
| 4 | Where does my text go? | Text for the three AI checks goes to the AI provider, which may keep it for a limited time. | `docs/known-limits.md`, "Documents are kept for a day" |
| 12 | When is my document deleted? | About 24 hours after the upload, or at once with Delete now at the bottom of this page. | `DeleteNow.tsx`, `review/deletion.py` |

**How long a check takes,** from the log of the app on AWS, read by the owner on 28 December 2026. It is the time of the check itself, without the upload. The page asks every 2 seconds whether it is ready, so a visitor can wait a little longer.

| Paragraphs | AI requests | Seconds |
|---|---|---|
| 20 | 6 | 6.0 |
| 400 | 12 | 16.8 |
| 1,950 | 0, too long for the AI checks | 3.2 |

**Each number is from one check only,** so the text says "in our tests" and "about". The owner approved the sentence with these numbers.

## The card

- Above the title: a button "Chapter 2 of 4: Review". On steps 1 and 15, which are in no chapter, step 1 shows the list at once, and on step 15 the button says "Chapters".
- The button shows the four chapters in place of the words, so the card does not grow. Choosing one goes to its first step, closes the list and puts the focus on the title. Escape closes the list first, and then the tour, like every other open question in the app.
- "5 of 15" stays. The twelve dots become four bars, one for each chapter, because 15 dots leave no room for Back and Finish.
- A box "In plain words" and the questions come below the text.
- The card may be taller than now (45% of the window) where there is room beside it. Back and Next stay in view if the words have to scroll.
- "About two minutes" beside "Take the tour" becomes "About three minutes", which the count of the new words confirmed.

## Tasks

Each one starts with tests that fail.

1. **The steps** (`lib/tour.ts`, `tour.test.ts`): 15 at most, every chapter in order, `stepOn` still finds the first step of a page, texts of at most two sentences, the numbers equal `backend/config.yaml`. A place kept from before is ignored when it does not exist.
2. **The card** (`TourCard.tsx`, `App.tsx`): the chapter line, the list, the jump with the mouse and the keyboard, Escape in two steps, the arrow keys while the list is open, the plain words, the questions, the recap.
3. **The new targets:** `file` in `UploadPage.tsx`, `summary` in `ReportPage.tsx`. The existing tests of all steps (`Tour`, `TourWords`, `Home`) run over all 15, in every state of the sample, with and without a name, and after a refresh at every step.
4. **The Help page** (`lib/help.ts`): one sentence about the chapters.
5. **A real browser,** with a temporary database and no key: all 15 steps at 1440 x 900, 1280 x 640 and 390 x 844, with and without a name. At each step: the card is fully in the window, covers neither the part nor Home, nothing is cut off, and Back and Next can be seen. Then every jump, Escape, Home and a refresh. The words of the whole tour are counted.
6. **The README, as its own commit:** the app is live on AWS, the status table and the test results, without the address or the code. `docs/known-limits.md` and the hosting plan stay for the next task.
7. **Pull request into `develop`.** The owner merges it, which starts a release.

## What the browser check showed

28 December 2026, in Chrome 159 on Windows, with the real app, a temporary database and no key.

- **Nine runs:** 1440 x 900, 1280 x 640 and 390 x 844, each with a name, without one, and after "Accept all fixes". Each run went through all 15 steps, opened every answer and the list of chapters, and tried all four jumps, a refresh, the arrow keys, Escape and Home. In the last version none found a problem: the whole card was in the window, no words had to be scrolled, and Next, Back, the X and Home could be pressed.
- **The answers of step 4 open one at a time.** With all of them open the card would be 557 pixels high, and on 1280 x 640 there is room for about 480. With one open it is at most 445.
- **"About three minutes":** the cards have 567 words, and 638 with every answer. That is 2.4 to 3.2 minutes at 200 to 240 words a minute. It is a count and not a visitor with a clock.

## Problems we hit

- On phones smaller than the three sizes (360 x 640 and 390 x 664), the card could leave the window on the Review page, because the panel with the buttons takes the lower half. There the card is now at most 40% of the window high. On step 8 and in the list of chapters the words then scroll, and Back and Next stay in view. The tests cannot see this, because they run without a real layout.
- With three Chromes at once, some pages took longer than 8 seconds and two rounds stopped early. The app's own answers took up to 11 seconds then. One after the other, all runs went through, so the numbers above come from those.

## Not in this plan

A first visit that opens the tour by itself, a tour for the owner's demo, other languages, and the limits of 2 checks at once and 50 a day, which only apply online. The Help page explains those.
