# Redesign: plan and progress

Spec: the owner's request of 28 December 2026, with the approved designs for Home, Review and Preview.
Status: approved and built on 28 December 2026. In review as a pull request into `develop`.

**Goal:** a new look and a new page structure on the API as it is. Review goes check by check.

## Decided

- Backend changes, only these: `GET /help` opens without the code, a Draft is named `(draft)`, and `GET /runs/{run_id}/original` gives the original text with its original fonts. The page asks for it only when a person chooses Original.
- An opened check has its own address, `#/review/<run>/<check>/<finding>`. Old links open the first screen.
- After a decision the next open finding of the same check is shown, with Undo for the last decision in view.
- The upload fields can be used before the access code is entered, and keep what was chosen. Check document leads to the code first.
- The live example beside the upload form goes away.
- "Delete document" everywhere, on Review and Preview.
- A blocked document keeps "Undo this fix and check again", beside a link to the finding.
- AI findings are decided one at a time. No batch, and no ready-made replacement.
- The tour keeps 15 steps. "Many fixes at once" moves from step 9 to step 7, because it is on the first screen.

## Steps

Part 1: shared style, Home and Upload
- [x] 1. Backend: `/help` open, `(draft)`, `/original`, each with tests
- [x] 2. Colours, fonts, shared header and dialog
- [x] 3. Home and Upload, with Scope

Part 2: Review
- [x] 4. First screen: cards, passed checks, checks that did not run, Apply all rule fixes
- [x] 5. An opened check: address, marks of that check only, the finding, the list
- [x] 6. Decisions, ticking and the three kinds of undo
- [x] 7. All checks once, then screenshots. **Stop**

After the owner's look at parts 1 and 2: seven changes
- [x] Buttons never break inside a word, and quotes use the font of the document
- [x] Two buttons for a finding that needs a person, with Replace wording
- [x] "This check is done", with the way back to the checks
- [x] Blue pages with dark bars, and white cards

Part 3: the rest
- [x] 8. Preview, Change report, Help, and all words about colours and buttons
- [x] 9. The tour, a decision record, README
- [x] 10. All checks, the walk in Chrome, the pull request. **Stop**

## Small choices made on the way

- The line beside Check document names what is still needed. The server, not the browser, refuses a wrong or large file.
- Scope shows the first four known limits, with a link to all of them in Help.
- A check and a finding have their own address, so a refresh and a link open the same finding. Previous and Next add nothing to the Back button.
- On a phone the panel is right under the marked paragraph, and the list is folded above the document.
- The band at the top is lower while a check is open, so that all buttons fit on a screen of 1440 x 900.
- Apply selected does not ask first, because Undo is beside it. Apply all rule fixes and both large undos ask.
- After the last finding of a check the page stays there, with Back to checks.
- After the access code runs out, the same finding opens again. Ticks and words that were not saved are gone.
- Quotes use the font of the document, but the size of the page, so that small or large text can be read.
- In the Preview, approved changes have a thin green underline. A blocked copy has no switch to the original, because the reason shows both texts.
- Draft is amber, because something still needs a person. The address of the Preview stays `#/download`, so old links work.
- At step 6 the tour points at a green and an amber word on the cards. Every step of the Review chapter opens its own part again, also when someone went elsewhere.
- While a question is open, the arrow keys do not move the tour.
- Messages of the API say "approved change" instead of "accepted change".

## Tested

- All automatic checks: 1,764 tests for the backend, 476 for the web page, both linters and the build.
- By the owner in Chrome, after part 2: all decisions, undo of one decision and of one check, refresh, Back, a phone, zoom at 200%, and 1,950 paragraphs with 5,790 findings.
- With a script that clicks in real Chrome, at 1440 x 900 and 390 x 844: the whole journey with the sample, all 15 steps of the tour, decisions, chapters and a refresh during the tour. At phone size also an own made-up document without the AI. The script checks that every button it presses is in view and not covered, and that no page is too wide.
- The new Preview with 1,950 paragraphs and 2,591 open findings, on a laptop: it opens in 9.5 seconds, and the original in 1 second.
- The change report, printed to a PDF from Chrome: white, with the table heads on every page.

## Not tested

- A real screen reader.
- Another browser than Chrome.
- A real blocked copy. The page was tried with a made-up refusal, because no safety check fails with the sample.
- The new pages on AWS. That comes with the release after the merge.
- The AI checks with a real key. The backend's checks have not changed.
