# Smart checklist: plan for build step 1

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: [../specs/smart-checklist.md](../specs/smart-checklist.md) (approved 26 December 2026)
Status: All five tasks are built and approved, with a last round of small fixes. The pull request waits for the owner.

**Goal:** the user chooses a document type and a font, and the report shows missing non-breaking spaces (check 1) and wrong spacing (check 2).

**Architecture:** the parser is fixed first, so a paragraph's text is exactly its runs joined together. Each new check is a pure function from text to a list of suggested edits, wrapped into the existing `Finding` model. The checks run only when the two choices are supplied. The evaluation supplies none, so it behaves as it does today.

**Tech stack:** Python 3.11+, python-docx, Pydantic, FastAPI, pytest. Nothing new to install.

## What is and isn't in this step

| In | Not in |
|---|---|
| The two choices, on `POST /check` | Accept, reject, undo and download (step 2) |
| Check 1 and check 2, as findings | Changing any document (step 2) |
| Font check uses the chosen font | Font as a fix (step 3) |
| Tab and line break fix in the parser | Pass / To fix / Needs a person results, and any front end |

Until the React page exists, the choices are tried through the form at `/docs`. The Streamlit app and `check_one.py` do not ask for the choices. They use Calibri 11 and leave out the new checks.

## Facts measured before planning

Run on commit `12be889`. No repository files were changed.

| Fact | Result |
|---|---|
| Existing checks | 98 tests pass, ruff passes |
| Sample documents | 40 documents, 844 paragraphs |
| Tabs, line breaks and non-breaking hyphens in them | None |
| Paragraph text already equals its joined run text | In all 40 |
| Rules-only evaluation on dev, compared with the saved `run_A_dev.json` | Same scores and same findings |
| Ordinary spaces in text such as `30 days`, where check 1 wants a non-breaking one | 78, in all 40 |

The last row is why the new checks must stay out of the evaluation. The labels do not cover them, so each finding would count as a false alarm.

Commit `4d855d9` stopped findings being lost in text with tabs. It did not fix the parser: `parser.py:71` still reads `fee<tab>within` as `feewithin`.

## Global constraints

- Work on `feature/checklist-spacing`, one pull request into `develop`. The owner merges it.
- No new packages, no AI calls, no AWS changes. Test text is made up.
- Before every commit, from `backend/`: `ruff check .` and `pytest -q`.
- Do not change `config.yaml`, `eval/`, `prompts/`, the sample documents, or the fields of `Finding`. The evaluation saves `Finding` as it is.
- Do not run `run_eval.py --run A`. It would overwrite the saved results. The tests below evaluate in memory.
- Do not score the held-out test documents. Task 1 reads only their text.

## Review focus

Inputs the spec implies but does not mention. Each has a test in the task shown.

1. Word splits `Section 4` across several runs: still found (Task 3).
2. The same mistake twice in one paragraph: two findings (Task 3).
3. Text inside a tracked insertion is checked, and tracked deletions are ignored (Task 4).
4. An upload without the choices, or with an unknown one: refused with 422, and no run is saved (Task 5).
5. A paragraph of 100,000 spaces: finishes in under 2 seconds (Task 4).

## How the evaluation keeps its results

1. The evaluation font stays in `config.yaml` as Calibri 11 pt, read through `settings.house_style`. Neither file changes.
2. The user's choices travel separately, as an optional `choices` argument that defaults to `None`. `run_eval.py` never passes it.
3. With `choices=None`, only the five existing rules run, using `settings.house_style`. This is separate from the user picking Calibri 11, which also runs the new checks.
4. The new checks are listed in `CHECKLIST_SKILLS`, not `RULE_SKILLS`. The evaluation builds its tables from `RULE_SKILLS`, so it gains no rows.
5. Task 1 proves the parsed text is unchanged. The prompts are built from that text, so the AI checks receive the same input. They are not re-run, because that costs money.

Task 2 adds a test that fails if any of this breaks.

## Tasks

### Task 1: Keep tabs and line breaks in the parsed text

**Files**
- Modify: `backend/src/docqa/parser.py`
- Test: `backend/tests/test_parser.py`, `backend/tests/test_rule_skills.py`

**Produces:** `Paragraph.text == "".join(run.text for run in paragraph.runs)`, for every paragraph. Tasks 3 and 4 depend on it, and step 2 will use it to find the run to edit.

First commit: the proof, passing on the **old** parser.

- [x] **1. Add the sample text test** to `test_parser.py`. The digest was taken from the current parser.

```python
SAMPLES = sorted(Path("data/synthetic").glob("*/*.docx"))
SAMPLE_TEXT_SHA256 = "e48ff10545051099631a5cf3475c4d3e1e6ae59d90ed1fa2807e87b6fcde9d19"

def test_text_of_all_40_samples_is_unchanged():
    text = {f"{path.parent.name}/{path.name}": [p.text for p in parse_docx(path).paragraphs]
            for path in SAMPLES}
    assert len(text) == 40
    digest = hashlib.sha256(json.dumps(text, sort_keys=True).encode()).hexdigest()
    assert digest == SAMPLE_TEXT_SHA256
```

- [x] **2. Run it.** `pytest -q tests/test_parser.py`. Expected: pass, with `parser.py` untouched.
- [x] **3. Commit** `test: pin the parsed text of the sample documents`. Git history then shows the test passing before and after the fix.

Second commit: the fix.

- [x] **4. Write the failing tests.**

| Test | Word content | Expected `text` |
|---|---|---|
| `test_tabs_and_line_breaks_are_kept` | `Pay the fee`, tab, `within`, line break, `30 days.` | `Pay the fee\twithin\n30 days.` |
| `test_non_breaking_hyphen_is_kept` | `long`, `w:noBreakHyphen`, `term` | `long-term` |
| `test_tab_stop_settings_are_not_text` | `Fee`, with a tab stop set on the paragraph | `Fee` |
| `test_tab_in_tracked_insertion_is_kept` | inserted `of<tab>invoice` | `inserted_text == ["of\tinvoice"]` |
| `test_text_is_the_runs_joined` | bold, plain, tab and inserted runs together | equals the joined run text |
| `test_numbering_reads_a_tab_after_the_number` (`test_rule_skills.py`) | headings `1.<tab>First`, `3.<tab>Third` | one finding: "jumps from 1 to 3" |

- [x] **5. Run them.** Expected: all fail except the tab stop test, which guards against a careless fix.
- [x] **6. Fix `read_paragraph`.** Build `text` by joining `run.text` from the runs it already collects. Build each `inserted_text` item the same way, from the runs inside that `w:ins`. python-docx already turns tabs, breaks and hyphens into characters there. Do not search for `w:tab` directly, because tab stop settings use the same tag. Leave `deleted_text` alone: no new check reads it.
- [x] **7. Run the full suite.** Expected: all pass, including the sample text test with the **same** digest. If the digest differs, fix the parser, never the digest.
- [x] **8. Commit** `fix: keep tabs and line breaks in paragraph text`.

### Task 2: The two choices

**Files**
- Modify: `backend/src/docqa/models.py`, `workflow.py`, `run_logging.py`, `storage.py`
- Test: `backend/tests/test_eval.py`, `test_workflow.py`, `test_run_logging.py`

**Produces**

```python
# models.py
DocumentType = Literal["us", "european"]          # european = European, financial or marketing
FontChoice = Literal["arial_10", "times_new_roman_12", "calibri_11"]   # calibri_11 added after Task 3

class CheckChoices(BaseModel):
    document_type: DocumentType
    font: FontChoice
    def house_style(self) -> HouseStyle: ...      # Arial 10, Times New Roman 12 or Calibri 11

# RunLog gains:  choices: CheckChoices | None = None
# workflow.py:   build_workflow(settings, client, choices: CheckChoices | None = None)
#                check_document(path, settings, client, choices: CheckChoices | None = None)
# run_logging.py: check_and_log(..., choices: CheckChoices | None = None), added last
#                 build_run_log(..., choices: CheckChoices | None = None), added last
# storage.run_report: returns "choices", None for older runs
```

- [x] **1. Pin the evaluation first.** Add to `test_eval.py`. It must pass before and after this task.

```python
def test_evaluation_still_uses_calibri_and_gives_the_saved_results():
    settings = load_settings()
    assert settings.house_style == HouseStyle(body_font="Calibri", body_size=11)
    saved = json.loads((run_eval.RESULTS_DIR / "run_A_dev.json").read_text(encoding="utf-8"))
    now = run_eval.evaluate("dev", settings, lambda: None, run="A")
    assert now["surfaced"] == saved["surfaced"]
    assert [d["findings"] for d in now["documents"]] == [d["findings"] for d in saved["documents"]]
```

- [x] **2. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_font_choice_sets_the_expected_font` | An Arial 10 paragraph passes with `arial_10` and is flagged with `times_new_roman_12`. A Times New Roman 12 paragraph gives the reverse |
| `test_without_choices_the_config_font_is_used` | A Calibri 11 paragraph passes, and an Arial 10 paragraph is flagged |
| `test_choices_are_saved_with_the_run` | `log.choices` and `run_report(...)["choices"]` hold both choices, or `None` when none were given |

- [x] **3. Run them.** Expected: the evaluation test passes and the new ones fail.
- [x] **4. Implement.** The `rules` node uses `choices.house_style()` when there are choices, otherwise `settings.house_style`. The database tables do not change: the run log is already stored as JSON.
- [x] **5. Run the full suite, then commit** `feat: add document type and font choices`.

### Task 3: Check 1, non-breaking spaces

**Files**
- Create: `backend/src/docqa/skills/rules/spaces.py` (shared by both checks), `non_breaking_spaces.py`
- Modify: `backend/src/docqa/skills/rules/__init__.py`, `workflow.py`, `run_logging.py`
- Test: create `backend/tests/test_spacing_rules.py`

**Produces**

```python
# spaces.py
@dataclass(frozen=True)
class SpaceEdit:
    start: int          # position in Paragraph.text
    end: int
    replacement: str    # one non-breaking space, one space or two spaces

def gaps(text: str) -> Iterator[tuple[int, int, str, str]]        # start, end, left, right
def to_finding(skill: str, paragraph: Paragraph, edit: SpaceEdit, issue: str, fix: str) -> Finding

# non_breaking_spaces.py
SKILL = "non_breaking_spaces"
def keeps_together(left: str, right: str) -> bool                 # Task 4 uses this too
def suggest(text: str) -> list[SpaceEdit]
def check(doc: Document) -> list[Finding]

# rules/__init__.py
CHECKLIST_SKILLS = (non_breaking_spaces.SKILL,)                   # Task 4 adds spacing
def run_checklist(doc: Document) -> list[Finding]                 # Task 4 adds document_type
```

**How it works**
- A gap is an unbroken run of ordinary and non-breaking spaces. Tabs and line breaks are not part of a gap.
- `left` and `right` are at most 60 characters each side. This keeps long paragraphs fast.
- If `keeps_together` is true and the gap is not already exactly one non-breaking space, suggest one.
- Headings and body text are both checked. Empty paragraphs and tables are not.
- A finding quotes the word before, the gap and the word after, exactly as in the document. Severity is `low` and confidence `1.0`.

**When a gap must be non-breaking**

| Rule | Left of the gap | Right of the gap |
|---|---|---|
| Reference | A keyword from the spec or its plural (also `Appendixes`), in any case | A number, one capital letter, a Roman numeral, or a bracketed label such as `(a)`, `(iv)` or `(2)` |
| Month then day | A full month name with a capital, with no day before it | A day from 1 to 31, with or without `st`, `nd`, `rd` or `th`. Not part of a longer number or a time |
| Day then month | The same kind of day, not part of a reference | A full month name with a capital |
| Name | `Mr.`, `Mrs.`, `Ms.`, `Dr.` | A letter |
| Name without a full stop | `Mr`, `Mrs`, `Ms`, `Dr` | A capital letter |
| Label | A single bracketed letter or Roman numeral. A bracketed number of up to three digits counts only after a reference keyword, after `condition`, `item`, `part`, `point`, `step`, `note` or their plurals, or where a list item can start: at the start of a line, or after `:` `;` `,` `.` `and` `or` | Any text |
| Number and unit | Digits, with or without brackets, that are not part of a reference | `day`, `week`, `month`, `year`, `hour` and their plurals, any of these after `business`, `working` or `calendar`, `million` or `billion`, in any case. `time` or `times`, in lower case only |

**Exceptions**
- **Reference or quantity:** a number straight after a keyword belongs to the reference, so `clause 5 time` gives `clause°5` and nothing else. There are two exceptions:
  - A day, week, month, year or hour (or the plural), with or without `business`, `working` or `calendar`, or `times`, follows the number. It is then always a quantity, as in `send Schedule 30 days before`.
  - `million`, `billion`, `minute(s)`, `business`, `calendar` or `working` follows the number, and the keyword is an ordinary noun: it is plural, or comes after `the`, `this`, `that`, `a`, `an`, `each`, `every`, `any`, `such`, `its`, `their`, `our` or `your`. `minute(s)` never gets a non-breaking space itself, and `business`, `calendar` and `working` get one only before a day, week, month, year or hour.
- **Later numbers in a reference:** in `clauses 4 and 5 time is`, the 5 also belongs to the reference. Before any other unit it is a quantity, as in `Section 4 and 30 days after`.
- **Month or quantity:** `In May 30 days` is not a date.
- **Percentages:** `this section 5% interest` is not a reference.
- **Pronoun:** `I` is not a reference when one of the words listed above, such as `this` or `the`, comes before the keyword. `A` still is, as in `the Series A Preferred`.
- **Joined labels:** there is no change after a label in a series, as in `(a) and (b)`, `(a) or (b)` and `(a) to (c)`. A single label keeps the space after it, also after a word such as `condition` or `paragraph`.
- **Copyright:** `(c)` followed by a four-digit year is left alone.

**Example text.** `°` is a non-breaking space, `·` an ordinary space where the count matters, and `⇥` a tab.

| Should change | Becomes |
|---|---|
| `See Section 4 below.` | `See Section°4 below.` |
| `the Series A Preferred` | `the Series°A Preferred` |
| `SECTION 4`, `Schedule B`, `Article IV` | `SECTION°4`, `Schedule°B`, `Article°IV` |
| `Sections 4 and 5` | `Sections°4 and 5` |
| `under paragraph (a) the Supplier` | `under paragraph°(a)°the Supplier` |
| `condition (a) is met`, `item (b) applies` | `condition (a)°is met`, `item (b)°applies` |
| `paragraph (c) sets out`, `paragraph (2) applies` | `paragraph°(c)°sets out`, `paragraph°(2)°applies` |
| `30 calendar months` | `30°calendar months` |
| `on January 5, 2026`, `January 5th` | `on January°5, 2026`, `January°5th` |
| `on 5 January 2026`, `5th January`, `31 May` | `on 5°January 2026`, `5th°January`, `31°May` |
| `Dr. Smith and Mrs. de Souza` | `Dr.°Smith and Mrs.°de Souza` |
| `Dr.··Smith` | `Dr.°Smith` |
| `In March 12 people attended` | `In March°12 people attended`. The owner wants this one |
| `Mr Smith`, `Mrs Jones`, `Ms Lee`, `Dr Élan` | `Mr°Smith`, `Mrs°Jones`, `Ms°Lee`, `Dr°Élan` |
| `shall (a) deliver under Section 4 and (b) invoice` | `shall (a)°deliver under Section°4 and (b)°invoice` |
| `within 30 days`, `a 12 month term` | `within 30°days`, `a 12°month term` |
| `2 weeks`, `24 hours`, `3 years` | `2°weeks`, `24°hours`, `3°years` |
| `within thirty (30) days`, `five (5) years` | `within thirty (30)°days`, `five (5)°years` |
| `$25 billion`, `2.5 million`, `twenty (20) million` | `$25°billion`, `2.5°million`, `twenty (20)°million` |
| `the Supplier may 5 times a year` | `the Supplier may 5°times a year`. The space before `5` stays |
| `send the schedule 30 days before` | `send the schedule 30°days before` |
| `send Schedule 30 days before` | `send Schedule 30°days before` |
| `30 business days`, `thirty (30) business days` | `30°business days`, `thirty (30)°business days` |
| `send Schedule 30 business days before` | `send Schedule 30°business days before` |
| `clause 5 time is of the essence` | `clause°5 time is of the essence` |
| `paragraphs (a) to (c)` | `paragraphs°(a) to (c)` |
| `clauses 4 and 5 time is` | `clauses°4 and 5 time is` |
| `under Section 4 and 30 days after` | `under Section°4 and 30°days after` |

| Should not change | Why |
|---|---|
| `This section explains`, `a series of meetings` | Normal use of the word |
| `this section (the "Fees")`, `this Section I will` | Not a reference |
| `Section°4`, `30°days` | Already correct |
| `January 2026`, `2026 January` | A year, not a day |
| `In this paragraph I confirm`, `30-day period` | Normal use, and no space to change |
| `32 January`, `January 45` | Not a day |
| `5 Times Square` | `time` and `times` count in lower case only |
| `10 minutes` | Not on the owner's list |
| `the Mr and Mrs titles`, `a Dr will attend` | No capitalised name follows |
| `two (2) copies`, `thirty (30) units`, `a loss of (25) compared with` | A quantity or amount, not a label |
| `items (a), (b) and (c) are due` | Joined labels |
| `Section°4(a) the Supplier` | The label is part of the number |
| `conditions (a) and (b) are met`, `(a) or (b)` | Joined labels |
| `thirty days`, `30-day`, `thirty business days` | No digit and space before the unit |
| `30 business meetings` | Not a period |
| `Section⇥4`, `(a)⇥the Supplier` | A tab, not a space |
| `(c) 2026 Acme` | Copyright notice |

- [x] **1. Write the failing tests.** One parametrised test per table, using a small test helper that applies the edits to the text. Every row is a case, and each "should not change" row expects `suggest(text) == []`. Add:

| Test | Checks |
|---|---|
| `test_reference_split_across_runs_is_found` | Runs `Sec` and `tion 4` give one finding, quoting `Section 4` |
| `test_same_mistake_twice_gives_two_findings` | `30 days or 30 days` gives two |
| `test_headings_are_checked_and_tables_are_not` | A heading containing `Section 4` gives one finding. A table cell containing `30 days` gives none |
| `test_new_checks_need_choices` (`test_workflow.py`) | `within 30 days` gives a finding with choices, and none without |
| `test_new_checks_appear_in_the_run_log` (`test_run_logging.py`) | The log counts the new skill with choices, and does not list it without |

- [x] **2. Run** `pytest -q tests/test_spacing_rules.py`. Expected: fail, because the module does not exist.
- [x] **3. Implement.** The `rules` node adds `run_checklist(...)` when there are choices. `build_run_log` adds `CHECKLIST_SKILLS` in the same case.
- [x] **4. Run the full suite.** Expected: all pass. The evaluation test and `test_every_rule_quote_is_in_its_paragraph` pass unedited.
- [x] **5. Commit** `feat: suggest non-breaking spaces`.

### After Task 3: Calibri and grouped font findings

Asked for by the owner on 26 December 2026.

**Files:** `models.py`, `display.py`, `storage.py`, `app/review_app.py`, with tests in `test_workflow.py`, `test_run_logging.py` and `test_review_app.py`.

- [x] **1. Third font.** `calibri_11` works like the other two. A document in a font that is not on the list is checked and accepted, not refused.
- [x] **2. Grouping.** `storage.run_report` returns `font_groups`, a list of `summary`, `count` and `findings`. One group covers one wrong font and size, for example "12 paragraphs: Body text is in Arial 10.0 pt; house style is Calibri 11 pt." The separate findings also stay in `report`, unchanged. The Streamlit report shows each group as one line that opens.

The grouping happens when a report is read, not when a document is checked. `Finding` and the evaluation are not affected.

### After Task 3: single labels and business days

Asked for by the owner on 26 December 2026, when approving Task 3.

- [x] **1. Single labels.** `condition (a)`, `item (b)` and `paragraph°(c)` keep a non-breaking space after the bracket. Joined labels stay as they were.
- [x] **2. Business, working and calendar days.** The space after the number is non-breaking. The space before "days" stays ordinary.

### Task 4: Check 2, spacing

**Files**
- Create: `backend/src/docqa/skills/rules/spacing.py`
- Modify: `backend/src/docqa/skills/rules/__init__.py`
- Test: `backend/tests/test_spacing_rules.py`

**Consumes:** `gaps`, `to_finding`, `SpaceEdit` and `keeps_together` from Task 3.

**Produces**

```python
SKILL = "spacing"
def suggest(text: str, document_type: DocumentType) -> list[SpaceEdit]
def check(doc: Document, document_type: DocumentType) -> list[Finding]
# CHECKLIST_SKILLS becomes (non_breaking_spaces.SKILL, spacing.SKILL)
# run_checklist becomes run_checklist(doc, document_type: DocumentType)
```

Only `is_body` paragraphs are checked. Headings are not.

**Order of decisions for each gap.** The first match wins.

1. The gap starts a line or the paragraph, or nothing follows on the line: the end of the paragraph, a line break or a tab. Leave it.
2. The gap has only non-breaking spaces: leave it. Someone put them there on purpose. A mix with ordinary spaces counts as a run of spaces.
3. The gap already has a right number of spaces, from the table below: leave it.
4. `keeps_together` is true: leave it to check 1.
5. Otherwise suggest the right number of spaces.

A **sentence end** is `.`, `:` or `?`, then any closing quotes or brackets.

| Gap | Right number of spaces |
|---|---|
| European, any gap | One |
| US, not after `.`, `:` or `?` | One |
| US, after a full stop that does not end a sentence | One |
| US, after a colon with underscores straight after the gap | One |
| US, could be read both ways | One or two. Three or more become one |
| US, after any other sentence end | Two |

A full stop **does not end a sentence** when:
- it belongs to a number or letter that starts the line, such as `1.`, `2.1.`, `a.`, `iv.` or `(a).`
- the word is always followed by more: `e.g i.e eg ie viz vs cf approx est tel Mr Mrs Ms Dr Messrs Prof Gen Rev Hon`
- the word is in this list, starts with a capital, and a digit follows: `No Nos Art Arts Sec Secs Cl Para Paras p pp Vol Fig Ex Sch App`
- a small letter follows, and the word is a single letter (`J.`, `U.S.`, `p.m.`) or in this list: `Inc Ltd Co Corp Plc Pty Bros Dept Sr Jr St Ave al etc`, or a short month name

It **could be read both ways** when:
- a capital letter or digit follows a single letter or a word in the last list, as in `J. Smith`, `Schedule B. The fee` and `Acme Ltd. The Supplier`
- a word in the `No` list is written in small letters before a digit, or comes before a letter, a Roman numeral or a blank, as in `App. B`, `Vol. II` and `No. [●]`
- a small letter follows any other word, or follows a closing quote or bracket, as in `asked "Is it due?" and left`
- it is part of an ellipsis
- it follows a possible list number, as in `Section 1. The Supplier` at the start of a line, or `as follows: 1. The Supplier`

Decimals, times and web addresses contain no spaces, so they are never touched.

**Example text**

| Text | US | European |
|---|---|---|
| `It ends.·The next starts` | `ends.··The` | no change |
| `It ends.··The next starts` | no change | `ends.·The` |
| `It ends.···The next starts` | `ends.··The` | `ends.·The` |
| `as follows:·the fee` | `follows:··the` | no change |
| `Is it due?·The fee` | `due?··The` | no change |
| `the "Fee."·The Supplier`, `(see below.)·The fee` | two spaces before `The` | no change |
| `See Section°4.·The fee` | `4.··The` | no change |
| `shall:·(a)°deliver` | `shall:··(a)°deliver` | no change |
| `The···Supplier shall` | `The·Supplier` | `The·Supplier` |
| `e.g.··this`, `No.··5`, `U.S.··law`, `Acme Ltd.··shall`, `5 p.m.··on` | one space | one space |
| `1.··The Supplier`, `2.1.··Fees`, `a.··Payment`, `iv.··Term` | one space | one space |
| `Acme Ltd.··The Supplier`, `Schedule°B.··The fee` | no change | one space |

| Should not change, either type | Why |
|---|---|
| `Section··4`, `Dr.··Smith`, `30··business days` | Check 1 reports them |
| `J.·Smith`, `Mr.·Smith`, `U.S.·law`, `U.S.·Government` | Initials and titles |
| `e.g.·this`, `i.e.·that`, `No.·5`, `5 p.m.·on` | Abbreviations |
| `Acme Ltd.·shall`, `Acme Ltd.·The Supplier` | An abbreviation, or could be one |
| `4.2 per cent`, `10:30`, `https://example.com/a:b` | Decimal, time and web address |
| `1.·The Supplier`, `2.1.·Fees`, `a.·Payment`, `iv.·Term` | Paragraph numbers |
| `due.⇥The`, `due.` + line break + `The`, `It ends.··` | Tab, line break, end of paragraph |
| `Stop!·Now` | The spec does not list exclamation marks |
| `due.The` | No space to correct, and it could be a web address |
| `due.°The` | Deliberate non-breaking space |

- [x] **1. Write the failing tests.** Parametrise both tables over both document types. Add:

| Test | Checks |
|---|---|
| `test_document_type_decides_the_spacing_findings` (`test_workflow.py`) | One document, two choices, different findings. None without choices |
| `test_non_breaking_check_wins` | `Section··4` and `Dr.··Smith` appear in check 1 only |
| `test_checks_agree_on_every_example` | For every example in Tasks 3 and 4, as written and with every space doubled: no space is in both checks, only spaces change, and the corrected text has nothing left to fix |
| `test_sentence_end_split_across_formatting_is_found`, `test_spaces_split_across_formatting_are_one_gap` | Bold and italic text on either side of the gap |
| `test_headings_and_tables_are_not_checked_for_spacing` | Double spaces there give none |
| `test_inserted_text_is_checked_and_deleted_text_is_not` | Tracked insertions and deletions |
| `test_spacing_is_fast_on_a_very_long_paragraph` | 100,000 spaces, or 25,000 sentences, finish in under 2 seconds |

- [x] **2. Run them.** Expected: the new tests fail.
- [x] **3. Implement, run the full suite, then commit** `feat: check spacing for the chosen document type`.

### After Task 4: answers on labels, colons and indents

Asked for by the owner on 26 December 2026, when approving Task 4.

- [x] **1. Numbered labels** work like letters, except for quantities such as `thirty (30) units`.
- [x] **2. Business, working and calendar** work with every period word.
- [x] **3. Colons in US documents** take two spaces, also after labels such as `Present:`. They take one when only a blank line of underscores follows, up to a tab or the end of the line.
- [x] **4. Spaces at the start of a paragraph** are left alone.
- [x] **5. `Gen.`** joins `Prof.`, `Rev.`, `Hon.` and `St.` as an abbreviation. `St.` can still end a sentence, as in `Main St. The`.
- [x] **6. Confirmed as built:** `signed by J.··Smith` in a US document, joined labels, and `Section 4(a) the Supplier`.

### Task 5: Ask for the choices on upload

**Files**
- Modify: `backend/src/docqa/api.py`, `backend/tests/test_api.py`, `README.md`, `docs/decisions/README.md`
- Create: `docs/decisions/0003-new-checks-stay-out-of-the-evaluation.md`

**Produces:** `POST /check` takes two required form fields, `document_type` and `font`, with the values from Task 2. The response gains `choices`. `/docs` shows both as lists.

- [x] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_upload_needs_both_choices` | Either one missing, or `font=georgia_11`: 422, and `GET /runs` is empty |
| `test_choices_are_returned` | They appear in the response and in `GET /runs/{id}` |
| `test_document_type_changes_the_spacing_result` | One generated document gives different `spacing` findings for `us` and `european` |
| `test_font_choice_reaches_the_font_check` | A Calibri 11 document passes with `calibri_11` and is flagged with `arial_10` |
| `test_docs_page_offers_the_choices_as_lists` | The API description lists the allowed values, and marks both fields as required |

- [x] **2. Update the existing API tests.** The `upload` helper sends `us` and `calibri_11`, the font of the sample. In `test_check_returns_report_and_queue` and `test_works_rules_only_without_a_key`, add `non_breaking_spaces` to the expected skills. This is intended: the sample contains `section 5` and `45 days`. It has no spacing mistakes in its body text.
- [x] **3. Implement, then run the full suite.**
- [x] **4. Try it for real.** Start the API with `DOCQA_DB_PATH` and `DOCQA_LOG_DIR` pointing at a temporary folder and no API key. Upload one made-up document as `us`, then as `european`. Record both results in the pull request.

  Done on 26 December 2026. The document had a heading, two paragraphs and a signature line. As `us` it gave four spacing findings: three missing second spaces and one double space between words. As `european` it gave two: one double space after a sentence, and the same one between words. Both gave the same three non-breaking space findings. Nothing was reported for the heading, `e.g.`, `Ltd.`, the paragraph number or `By: ____`. An upload without the choices returned 422, and no run was saved.

- [x] **5. Update the documents.** In `README.md`, change the "Non-breaking space check" row to say the check exists in the backend. The decision record explains why the evaluation keeps Calibri 11 and leaves out the new checks. The cost is that no evaluation score covers them, only tests.
- [x] **6. Commit** `feat: ask for document type and font on upload`. Not pushed. Open the pull request only when the owner asks.

### After Task 5: last fixes before the pull request

Asked for by the owner on 26 December 2026. They replace points 1, 3 and 4 of the list after Task 4 where they differ.

- [x] **1. Numbered labels** need a word such as `paragraph` or `condition` before them, or the start of a list item.
- [x] **2. A blank of underscores** straight after a colon keeps one space in US documents, even with text after the blank.
- [x] **3. Spaces straight after a line break** are left alone, like those at the start of a paragraph.
- [x] **4. `README.md`** describes the backend, how to install it and how to run the tests.

### Before the pull request: positions, what was not checked, and font advice

Asked for by the owner on 26 December 2026. One commit each.

**1. Exact positions**

- [x] `SpaceFinding` in `models.py` adds `start_position`, `end_position` and `replacement` to a `Finding`. Both space checks return it. `Finding` itself keeps its fields, because the evaluation saves all of them.
- [x] The `findings` table has the same three columns, empty for other checks. The API returns them with every finding. Positions count characters in `context`, the saved paragraph text.
- [x] `storage.connect` adds the columns to a database made before this change and keeps its rows. Findings saved earlier have no position.
- [x] Tests are in `test_positions.py`: the same reference twice, applying the saved edits to the text, an old database, and several requests opening an old database at once.

Accept, undo and the download are still step 2.

**2. What was not checked**

- [x] `storage.run_report` returns `not_checked`, a list of sentences, so the API and the Streamlit page both have it: tables with their number, headers, footers and footnotes, headings for font and spacing, and each AI check that did not run with its reason. The status stays as it was.
- [x] A run without choices also says that non-breaking spaces and spacing were not checked. A refused file says that nothing was checked.
- [x] The list is worked out from the run log when a report is read, so earlier runs have it too.

**3. Font advice that fits the cause**

- [x] The parser also records the font and size set by hand on each run, and those the paragraph's style gives.
- [x] With choices, a wrong font or size set by hand gives the advice to clear it, and a wrong style gives the advice to change that style, by name, to the chosen font. When both are wrong, the advice says both.
- [x] Without choices the advice is the same sentence as before, because the saved evaluation results contain it.
- [x] Only `suggested_fix` changed. The same text is reported as before, and no document is changed.

**4. The real font of each run**

Added on the same day, after a test showed that a document whose font comes only from the Word theme got no font findings.

- [x] `fonts.py` works out the font and size in Word's order: by hand, character style, paragraph style, document defaults, with theme fonts at every level.
- [x] A wrong character style is named in the advice, like a paragraph style.
- [x] A font that cannot be worked out is never guessed. The "not checked" list says "The font of N paragraphs could not be read", counting body paragraphs only.
- [x] Styles that are based on each other no longer make the parser run for ever.
- [x] The parsed text and every rule finding on the 40 samples are the same before and after. The test documents were compared, not scored.

### Fixes after testing with a file saved by Word

Asked for by the owner on 26 December 2026. One commit each, tested with made-up text.

- [x] **1. CSS words as font names.** `inherit`, `initial` and similar words, and general names such as `sans-serif`, are reported as text without a real font name. The advice does not change.
- [x] **2. Web addresses in bold.** The heading style check leaves out a paragraph with `http://`, `https://`, `www.` or a name with a common ending, such as `example.co.uk`.
- [x] **3. Mixed spaces.** `worldwide.°·We` is a run of two spaces, so it becomes one for European documents. Check 1 still comes first, as in `Section°·4`.

## Known limits after this step

- A US sentence ending in a listed abbreviation or a single letter, such as `Schedule B. The fee`, is not corrected. For the same reason `signed by J.··Smith` is not reduced to one space in a US document. Missing one is safer than a wrong suggestion.
- An abbreviation that is not listed, followed by a capital letter or a digit, is read as a sentence end in a US document. `Capt. Smith` gets a wrong suggestion of two spaces.
- Two or more non-breaking spaces with no ordinary space between them are left alone, unless check 1 wants the gap.
- One ordinary and one non-breaking space after a US sentence count as the right two spaces, so nothing is suggested.
- A numbered list inside a sentence needs punctuation, `and` or `or` before the number. In `shall (1) deliver and (2) invoice`, only `(2)` gets a non-breaking space.
- For the same reason, a negative amount after a comma, `and` or `or` still looks like a label, as in `in 2025, (25) in 2026`.
- `the 5th day` and `the 1st time` are not changed. Only a plain number counts before a unit.
- `under clause 5 days means` is suggested as `5°days`, because days after a number always count as a quantity.
- The font is the one Word uses for Latin text. Word can use another font for East Asian or right-to-left text, and that is not checked.
- When neither the styles nor the document defaults set a font or size, the paragraph counts as "could not be read". Word would use its own built-in default there.
- The font advice covers the text that the finding quotes. If other text in the same paragraph is wrong for another reason, it shows up on the next check.
- The advice names the paragraph's own style, even when that style takes the font from another one, such as `Body Text` from `Normal`.
- Without choices, in the Streamlit app and `check_one.py`, the font advice is still the old fixed sentence.
- Positions count characters the way Python does. JavaScript counts an emoji as two, so the front end must not use a position directly on text that may contain one.

## Notes for build step 3: font as a fix

- **The fix must cover every wrong part.** The font check stops at the first wrong font in a paragraph and reports only that one. That is enough to flag the paragraph, but not to correct it. A paragraph with Arial in one place and Georgia in another gives one finding, for Arial. The fix must correct both, and every other part with the wrong font or size.
- **Test to write first:** a paragraph with two different wrong fonts, one wrong size and some correct text. After the fix, all of it has the chosen font and size, and bold and italics are kept.
- **The count has the same gap.** The grouped line counts paragraphs by their first wrong font, so Georgia is not counted in the example above. Decide in step 3 whether to report every wrong part. That would change the saved evaluation findings, unless it applies only when the user has made choices.

## Answers from the owner

Given on 26 December 2026, before Task 3.

1. Headings are checked for non-breaking spaces, but not for spacing.
2. A day and a month stay together in either order.
3. `Mr`, `Mrs`, `Ms` and `Dr` count without a full stop when a capitalised name follows.
4. Numbers written only as words do not count.

## Problems we hit

- **Fonts:** the parser read fonts only from formatting by hand and paragraph styles. New Word documents usually set the font in the theme, so the font check passed them without looking. Our samples all set the font in `Normal`, which hid it.
- **Task 4:** the speed test for 25,000 sentences took over half of its limit and failed on a busy machine. The abbreviation patterns now search only the last word, and the paragraph number patterns run only after a number. The time went from 1.3 to about 0.7 seconds. The speed tests now take the best of three runs in processor time, with the same limit.
- **Task 4:** trying the finished check on harder text showed that `the Supplier's. The fee` was missed, because the last `s` looked like an initial. It also gave wrong suggestions for `Vol. II`, `No. [●]` and `(a). The Supplier`. All now have tests.
- **Task 3:** trying the finished check on harder text showed that `(a)(i) the Supplier` and `the Series A Preferred` were missed. Both now have tests. The second came from an exception in this plan that was too broad.
- **Task 3:** a paragraph of 50,000 words took several seconds. Each rule now looks at the cheaper side of the gap first, which brings it to about a third of a second.
