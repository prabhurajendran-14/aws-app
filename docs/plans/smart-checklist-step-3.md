# Smart checklist: plan for build step 3, font and size

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task, in one session without subagents. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: [../specs/smart-checklist.md](../specs/smart-checklist.md), check 5 and sections 5 to 9. Step 2: [smart-checklist-step-2.md](smart-checklist-step-2.md), merged.
Status: Approved by the owner, 26 December 2026.

**Goal:** accepting a font finding sets the chosen font and size on every wrong piece of text in that paragraph, and nothing else.

**Architecture:** a font fix is a new kind of change, `FontFix`, next to `TextEdit`. It holds the numbers of the wrong runs (a run is a piece of text with one formatting), worked out from the original on each request. Text edits change characters and never add or remove runs, so the two kinds cannot get in each other's way. The three safety checks learn one exception: font name and size may differ on exactly those runs.

**Tech stack:** as in step 2. Nothing new to install.

**Not in this step:** quotes, justification, page breaks and headings (checks 3, 6, 7 and 9). They wait until the app is live.

## Facts measured before planning

A throwaway script on commit `464524f` changed the fonts of the 30 dev samples in memory.

| Chosen font | Font findings | Fixed | Left as a flag | Reported again after the fix |
|---|---|---|---|---|
| Arial 10 | 418 | 417 | 1, tracked changes | 0 |
| Times New Roman 12 | 416 | 415 | 1, tracked changes | 0 |
| Calibri 11 | 7 | 7 | 0 | 0 |

Two things in today's code would break this feature:

- `checklist_again` ignores any finding that was there before. A font fix that did nothing would pass. Task 2 changes this.
- The font check reports Wingdings as a wrong font. Leaving it alone would then block every such download. Task 1 makes the check skip symbol fonts.

## Global constraints

- Work on `feature/checklist-formatting`, from an up-to-date `develop`. One pull request, merged by the owner.
- Only `word/document.xml` changes. `styles.xml` never does.
- The corrected file is always built from the original plus the accepted decisions.
- No new packages, AI calls or AWS changes. Do not change `config.yaml`, `eval/`, `prompts/`, the samples or the fields of `Finding`. `test_eval.py` must pass unchanged.
- Document text never goes into the logs. Test text is made up.
- Before every commit, from `backend/`: `ruff check .` and `pytest -q`.

## Rules

**What is set.** On each wrong run: `w:ascii`, `w:hAnsi` and `w:cs` to the chosen font, `w:sz` and `w:szCs` to the size in half points. `w:asciiTheme`, `w:hAnsiTheme` and `w:cstheme` are removed. The East Asian font settings stay, because the check does not read them. Name and size are always both set.

**Which runs.** Every visible run with any text, also only spaces, whose font or size is wrong by `font_and_size.is_wrong`. Runs in a symbol font are never wrong: Symbol, Wingdings, Wingdings 2, Wingdings 3, Webdings.

**When it stays a flag.** The reason is shown, and the user can mark it "correct in Word" or "not a problem".

| Paragraph | Reason shown |
|---|---|
| Holds `w:ins`, `w:del`, `w:moveFrom`, `w:moveTo`, `w:rPrChange` or `w:pPrChange` | This paragraph has tracked changes. |
| A wrong run is in a Word field, such as an automatic cross-reference | The existing sentence for fields |
| A wrong run is in a text box, content control or other unknown part | The existing sentence for that part |

## Review focus

Inputs the request implies but does not mention. Each has a test in the task shown.

1. Accented letters and curly quotes, which Word takes from `hAnsi`: they get the new font too (Task 1).
2. A Wingdings tick in a paragraph with wrong text: the text is fixed, the tick is not, and the download works (Tasks 1 and 3).
3. An automatic cross-reference in a wrong paragraph: a flag with a reason (Task 1).
4. A space in its own run with the wrong font: it is fixed too, so words typed there later are right (Task 1).
5. A font finding left undecided next to an accepted space fix: still a draft, not blocked (Task 3).

## Tasks

### Task 1: Change the font of chosen runs

**Files**
- Create: `review/font_fix.py`, `backend/tests/test_font_fix.py`
- Modify: `review/models.py`, `review/word_text.py`, `fonts.py`, `parser.py`, `skills/rules/font_and_size.py`, `backend/tests/word_xml.py` (a helper for a run with any `w:rPr` content), `backend/tests/test_rule_skills.py`

**Produces**

```python
# models.py
class FontFix(BaseModel, frozen=True):
    finding_id: int
    paragraph_index: int
    runs: tuple[int, ...]            # numbers in visible_runs(p)
    font: str
    size: float                      # points

# fonts.py, also used by parser.read_run, no change in behaviour
def of_run(self, r_element, p_element) -> Font               # method of FontReader

# word_text.py
def cannot_reach(char: Character) -> str | None              # the field and container part of cannot_edit
def apply_font(p, fix: FontFix) -> None
def corrected_docx(original: bytes, edits: Sequence[TextEdit], fonts: Sequence[FontFix] = ()) -> bytes

# font_fix.py
def wrong_runs(p, fonts: FontReader, style: HouseStyle) -> tuple[int, ...]
def cannot_change_font(p, runs: Sequence[int], fields_open: int = 0) -> str | None
```

- `is_wrong` returns `False` for a font in `SYMBOL_FONTS`.
- `apply_font` uses python-docx to add `w:rFonts` and `w:sz`, which keeps the order Word needs. `w:szCs` goes straight after `w:sz`.
- `corrected_docx` applies the text edits, then the fonts. It returns the original bytes only when both lists are empty.

- [ ] **1. Write the failing tests.** The chosen font is Arial 10, so `sz` is `20`.

| Test | Checks |
|---|---|
| `test_every_wrong_run_is_set` | Runs in Calibri 11, Arial 10, a single space in Calibri 11, and Arial 14 give `wrong_runs == (0, 2, 3)`. After the fix `wrong_runs == ()`, and run 1 has the same XML as before |
| `test_font_from_the_style_is_overridden_on_the_text` | Normal is Calibri 11 and the run has no `w:rPr`. The run becomes Arial 10, and `word/styles.xml` has the same bytes |
| `test_theme_font_is_removed` | With all three theme attributes set, none is left, and `ascii`, `hAnsi` and `cs` are `Arial`. A `w:eastAsiaTheme` stays |
| `test_other_formatting_is_kept` | A run with bold, italic, underline, colour, superscript, highlighting and a character style, inside a link: every other child of `w:rPr` and the link target are identical |
| `test_symbol_font_is_left_alone` | One case per symbol font: not in `wrong_runs`, and not reported by the font check |
| `test_paragraph_that_cannot_be_changed` | One case per row of the flag table gives its reason. The same field in the right font gives `None` |
| `test_font_and_text_edit_together` | `See  Section 4` in Calibri 11 with a space edit and a font fix gives `See Section 4` in Arial 10 |

- [ ] **2. Run** `pytest -q tests/test_font_fix.py`. Expected: fail, because the module does not exist.
- [ ] **3. Implement, run the full suite, then commit** `feat: set the chosen font on the wrong text of a paragraph`.

### Task 2: Allow only accepted font changes

**Files**
- Modify: `review/safety.py`, `review/word_text.py` (`skeleton`), `backend/tests/test_safety.py`, `backend/tests/test_corrected_document.py`

**Consumes:** everything from Task 1.

**Produces**

```python
# word_text.py: leaves out font name and size on these runs, and w:rFonts or w:rPr if then empty
def skeleton(p, any_font_in: Collection[int] = ()) -> bytes

# safety.py: each gets one new last parameter, so existing calls still work
def keeps_formatting(before, after, edits, font: FontFix | None = None) -> bool
def check_edits(p, edits, fields_open: int = 0, font: FontFix | None = None) -> str | None
def same_document(original, corrected, edits, fonts: Sequence[FontFix] = ()) -> list[Problem]
def checklist_again(corrected, edits, findings, choices, fonts: Sequence[FontFix] = ()) -> list[Problem]
# new
def check_font(p, finding: SavedFinding, fix: FontFix, fields_open: int = 0) -> str | None
```

- `keeps_formatting` compares both paragraphs with the font left out on `font.runs` only. It then checks that each of those runs has exactly the chosen font and size and no theme font. It does not call `apply_font`, so a mistake there is noticed.
- `check_font` gives a reason if the paragraph text is not the saved `context`, if `runs` is empty, from `cannot_change_font`, or from `check_edits` on a copy.
- `same_words` stays as it is. A font fix never explains a changed word.
- `checklist_again`: any font finding in a paragraph with an accepted font fix is a problem, "The fix is still needed", even though it was there before.
- A problem in a paragraph with a font fix names that fix, unless a text edit is the cause. Its place is the whole paragraph.

- [ ] **1. Write the failing tests.** One document: paragraph 0 has a bold run and a plain run, both wrong, and one right run. Paragraph 1 is also wrong, but not accepted. Start from a good corrected copy, then damage it.

| Test | Damage | Found by |
|---|---|---|
| `test_good_font_fix_passes` | None | Nothing: all three checks return `[]` |
| `test_damage_next_to_a_font_fix_is_noticed` | Bold lost on a fixed run | `same_document`, names the fix |
| | Colour or superscript changed on a fixed run | `same_document`, names the fix |
| | Font changed on the right run of paragraph 0 | `same_document`, names the fix |
| | Font changed in paragraph 1 | `same_document`, "No accepted change explains this." |
| | A fixed run set to Georgia, or to 12 pt | `same_document`, names the fix |
| | A word changed in paragraph 0 | `same_words` |
| | Normal changed to Arial in `styles.xml` | `same_document`, "other than its text" |
| `test_font_fix_that_did_nothing_is_noticed` | The original, checked as if the fix was made | `checklist_again`, "still needed", names the fix |
| `test_unsafe_font_fix_is_not_offered` | `check_font` with another `context`, no runs, or a tracked change | Each gives a reason |

- [ ] **2. Run** `pytest -q tests/test_safety.py tests/test_corrected_document.py`. Expected: the new tests fail.
- [ ] **3. Implement, run the full suite, then commit** `feat: allow only accepted font changes in the safety checks`.

### Task 3: Accept, undo and download

**Files**
- Modify: `review/service.py`, `scripts/correct_one.py`, `backend/tests/test_decisions.py`, `backend/tests/test_corrected_document.py`, `backend/tests/test_review_api.py`, `README.md`, `docs/decisions/README.md`
- Create: `docs/decisions/0005-set-fonts-on-the-text.md`

**Consumes:** everything above.

- `OpenReview` works out a `FontFix` for each font finding while the original is open. The accepted ones go to `corrected_docx`, `same_document` and `checklist_again`.
- `check_together` passes the paragraph's font fix, accepted or new, to `check_edits` with the text edits. Font fixes never conflict with text edits.
- A font finding that can be fixed is `kind="fix"`. Its `after` equals its `quote`, because no word changes, and its `suggested_fix` is "Set the wrong text in this paragraph to Arial 10 pt." A flag keeps today's advice for Word.
- The API and the saved data keep their shape. Font fixes appear in `fixes_per_check`, so Accept all includes them.
- Three existing tests replace `corrected_docx` with a function of two arguments. Give those a third.
- `correct_one.py` prints `suggested_fix` when `after` equals the quote.

- [ ] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_accept_all_with_fonts_on_a_sample` | The three samples of `test_accept_all_on_a_sample`, checked for Arial 10: no problems, and checking the corrected copy finds no font fix |
| `test_font_space_and_typed_fix_in_one_paragraph` | All three accepted. Undo each in turn, and the other two stay. Undo all gives the original bytes |
| `test_tracked_changes_keep_the_flag` | `kind` is `flag`, with the reason, and the actions are `correct_in_word` and `not_a_problem`. `accept` is refused, and Accept all leaves it out |
| `test_symbol_in_a_fixed_paragraph` | A Wingdings run next to wrong text: the result is `ready`, and the Wingdings run is unchanged |
| `test_undecided_font_does_not_block` | Only the space fix accepted: `draft`, no problems |
| `test_broken_font_fix_blocks_the_download` | A patched `corrected_docx` that loses bold, changes a word, or changes `styles.xml`: each gives `blocked` and no file |
| `test_font_fix_through_the_api` | Upload in the wrong font, accept, download: the text is in the chosen font |

- [ ] **2. Run them.** Expected: fail.
- [ ] **3. Implement, then run the full suite.**
- [ ] **4. Update the documents.** `README.md`: font is now a fix. Decision 0005: fonts are set on the text and not in the styles, what that costs, and that it adds one exception to 0004.
- [ ] **5. Try it for real.** Run `correct_one.py` with `--font arial_10` on a made-up document with bold text, a link, a theme font, a Wingdings symbol and a tracked change. **The owner opens the result in Word**, because the tests cannot prove what Word shows.
- [ ] **6. Commit** `feat: accept a font fix and download it`. Open the pull request only when the owner asks.

## Known limits after this step

- **Styles are not corrected.** `styles.xml` stays as it is, because a style can also affect headings and tables. New text typed in Word later still gets the old font. The advice for changing the style is still in the report.
- **Automatic list numbers and bullets keep their old font.** Word takes it from the paragraph mark or the list, not from the text.
- The size of text in a symbol font is no longer checked.
- Text whose font could not be read, but whose size is right, is not changed. The report gives the number of such paragraphs.
- Headings, tables, headers, footers and footnotes are not changed, because they are not checked.

## Questions for the owner, answered 26 December 2026

1. **Wrong text in an automatic cross-reference.** Word can restore the old font when it updates the field. The plan keeps the whole paragraph as a flag. Contracts with many cross-references will then have many flags. **Answer:** yes, and the message must say why.
2. **Bold lines that look like headings.** They count as body text, so Accept all also changes their font and size. In the samples these are 6 of 418 findings, and check 8 flags them too. **Answer:** yes, include them. Bold must be kept.
3. **Automatic list numbers.** After a fix, "1." can be in the old font next to text in the new one. Setting it on the paragraph mark would correct many of these, but goes beyond "the text itself". **Answer:** a known limit, written in the spec.
4. **Order of work.** **Answer:** the font fix first. Deleting documents comes with the S3 and DynamoDB work.

The owner also asked for these:

- Skipping symbol fonts does not change the saved evaluation results.
- When one paragraph has an accepted font fix and a spacing or typed fix, undoing either one leaves the other in place.
- Accept all skips a paragraph that cannot be fixed, and still fixes the rest.

## Problems we hit

None yet.
