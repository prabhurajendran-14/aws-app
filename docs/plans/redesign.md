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
- [ ] 7. All checks once, then screenshots. **Stop**

Part 3: the rest
- [ ] 8. Preview, Change report, Help, and all words about colours and buttons
- [ ] 9. The tour, a decision record, README
- [ ] 10. All checks, the walk in Chrome, the pull request. **Stop**

## Small choices made on the way

## Not tested
