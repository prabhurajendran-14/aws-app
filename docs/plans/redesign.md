# Redesign: plan and progress

Spec: the owner's request of 28 December 2026, with the approved designs for Home, Review and Preview.
Status: approved by the owner on 28 December 2026. In progress on `feature/redesign`.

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

Part 3: the rest
- [ ] 8. Preview, Change report, Help, and all words about colours and buttons
- [ ] 9. The tour, a decision record, README
- [ ] 10. All checks, the walk in Chrome, the pull request. **Stop**

## Small choices made on the way

- The line beside Check document names what is still needed. The server, not the browser, refuses a wrong or large file.
- Scope shows the first four known limits, with a link to all of them in Help.
- A check and a finding have their own address, so a refresh and a link open the same finding. Previous and Next add nothing to the Back button.
- On a phone the panel is right under the marked paragraph, and the list is folded above the document.
- The band at the top is lower while a check is open, so that all buttons fit on a screen of 1440 x 900.
- Apply selected does not ask first, because Undo is beside it. Apply all rule fixes and both large undos ask.
- After the last finding of a check the page stays there, with Back to checks.
- After the access code runs out, the same finding opens again. Ticks and words that were not saved are gone.

## Not tested

After part 2:

- The tour still describes the old Review page, so its tests fail until step 9.
- Clicking through a whole review in a browser. The screenshots show the pages, and the automatic tests press the buttons.
- A document near 2,000 paragraphs and 2,000 findings on the new page.
- Zoom at 200%, and a real screen reader.
