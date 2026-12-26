# Smart checklist: plan for build step 2

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: [../specs/smart-checklist.md](../specs/smart-checklist.md), sections 5 to 10. Step 1: [smart-checklist.md](smart-checklist.md), merged.
Status: Approved by the owner on 26 December 2026. All seven tasks are built. The owner opened corrected files from Task 6 in Word without a warning.

**Goal:** the user accepts, rejects, types or undoes changes, and downloads a corrected `.docx` that has passed three safety checks.

**Architecture:** the original file and a list of decisions are the only things saved. Everything else is worked out from them on each request: the text and highlights, the fixes on offer, the corrected file and its result. A fix changes only the characters inside existing Word text elements, so formatting, links and tracked changes are never rebuilt. The logic is plain functions in a new `docqa/review/` package. Files and the database sit behind two small interfaces.

**Tech stack:** Python 3.11+, python-docx, Pydantic, FastAPI, SQLite, pytest. Nothing new to install.

## What is and isn't in this step

| In | Not in |
|---|---|
| Review data: every paragraph, placeholders, findings with positions | The React screen |
| Accept, reject, accept all, undo, undo all, history | Sign-in. The reviewer types a name |
| Typed replacements for the three AI checks | Font as a fix (step 3) |
| Checks before a fix is offered and before the download | Running the AI checks again on the corrected copy, because it costs money |
| Ready, Draft and Blocked, and the corrected `.docx` | S3 and DynamoDB, and deleting documents (answer 1) |

## Positions and JavaScript

**Yes: every position the API returns counts characters the way JavaScript does** (UTF-16 units), so the front end can use `text.slice(start, end)` directly.

- Python counts an emoji as one character and JavaScript counts it as two. Positions are saved and used the Python way, and converted in one place, `api_positions.py`.
- This also changes `start_position` and `end_position` in `POST /check`, `GET /runs/{id}` and `GET /review-queue`, so the API never mixes the two. They differ only after an emoji or another rare character.
- The front end never sends a position. It sends finding IDs.

## Facts measured before planning

Run on commit `e9560d1` with throwaway scripts outside the repository.

| Fact | Result |
|---|---|
| Existing checks | 750 tests pass in 79 seconds, ruff passes |
| Quotes in the saved AI and rule results on dev (runs B to E) | Every quote appears exactly once in its paragraph |
| Accepting a random part of the space fixes, 164,032 tries on 1,200 texts | Never creates a new space problem |
| Changing text inside existing `w:t` elements, in 8 trial cases like those in Tasks 1 and 3 | Text correct, all other XML identical |
| Trying 3,000 fixes one by one on paragraph copies | 0.4 seconds |
| Full parse of 500 paragraphs with 4 runs each | 3.0 seconds. Reading only the text takes 0.12 |
| Replacing only `word/document.xml` in the zip | Every other part is byte for byte the same |

What the parser does today with less common content:

| Content | Today |
|---|---|
| Text box | Its text is joined to the paragraph, twice |
| Text moved with tracked changes | The old and the new place both count as text |
| Word field, such as an automatic cross-reference | Its result is read as normal text |
| Content control around whole paragraphs | Skipped, and nothing says so |

A fix in the first three would be lost or would damage the file, so none is offered there. The fourth gets a placeholder.

## Global constraints

- Work on `feature/checklist-approve`, one pull request into `develop`. The owner merges it.
- The original file is written once and never changed. The corrected file is always built from the original plus the accepted decisions, and is never saved.
- No new packages, no AI calls, no AWS changes. Test text is made up.
- Do not change `config.yaml`, `eval/`, `prompts/`, the sample documents, or the fields of `Finding`.
- Document text, typed text and file names never go into error logs.
- Before every commit, from `backend/`: `ruff check .` and `pytest -q`. While working on a task, run only its own test file. The full suite can be split by test file into parts that run side by side.

## Review focus

Inputs the spec implies but does not mention. Each has a test in the task shown.

1. A cross-reference that Word fills in itself: no typing, with a reason, because Word would overwrite it (Task 1).
2. Text in a text box: highlighted, but no fix offered (Task 1).
3. An emoji before a highlight: the highlight is in the right place in JavaScript (Task 2).
4. Two tabs deciding at the same moment: one is saved, the other is told to try again (Task 4).
5. A run checked before this step, or without choices: a clear message, not an error page (Task 5).

## Design

### Files

| File in `backend/src/docqa/` | Job |
|---|---|
| `review/models.py` | The data shapes below |
| `review/word_text.py` | Read and change text in Word XML, and build the corrected file |
| `review/places.py` | Find where each quote is, list paragraphs and placeholders, convert to JavaScript positions |
| `review/typed_text.py` | Turn typed text into small edits |
| `review/safety.py` | Checks before offering a fix, and the three checks before the download |
| `review/decisions.py` | Which decisions are allowed, and what the history adds up to |
| `review/stores.py` | The two interfaces and their local versions |
| `review/service.py` | Joins the parts for the API |
| `parser.py`, `storage.py`, `config.py`, `api.py` | Small additions |

### Shared shapes (`review/models.py`)

Each task adds the ones it needs.

```python
Action = Literal["accept", "reject", "replace", "correct_in_word", "not_a_problem", "undo"]

class TextEdit(BaseModel, frozen=True):      # positions the Python way, in Paragraph.text
    finding_id: int
    paragraph_index: int
    start: int
    end: int                                 # equal to start for an insertion
    replacement: str
    spaces_only: bool                        # True for checks 1 and 2, False for typed text

class SavedFinding(BaseModel): ...           # one row of the findings table, same names and types
class CheckedRun(BaseModel):
    run_id: str
    document: str
    status: str
    choices: CheckChoices | None
    failed_skills: dict[str, str]
    not_checked: list[str]
    findings: list[SavedFinding]             # routes "reported" and "queued" only

class HistoryEntry(BaseModel):               # one click, so "accept all" is one entry
    number: int                              # 1, 2, 3... within the run
    action: Action
    finding_ids: list[int]
    text: str | None = None                  # typed text, for "replace"
    reviewer: str
    at: str                                  # ISO 8601, UTC

class Place(BaseModel):
    start: int
    end: int
    exact: bool                              # False: the whole paragraph is highlighted
    repeated: bool = False                   # the quote appears more often than it was reported

class Problem(BaseModel):
    check: Literal["same_words", "same_document", "checklist_again"]
    message: str
    finding_id: int | None = None            # the fix that caused it
    paragraph_index: int | None = None
    start: int | None = None                 # in the original text
    end: int | None = None
    original_text: str | None = None
    new_text: str | None = None

class Result(BaseModel):
    result: Literal["ready", "draft", "blocked"]
    problems: list[Problem]
    undecided: list[int]
    correct_in_word: list[int]
    checks_not_run: dict[str, str]
    not_checked: list[str]
```

### Rules for decisions

| Item | Allowed while undecided |
|---|---|
| Fix that passed the checks | `accept`, `reject` |
| Any flag, and a fix that failed the checks | `correct_in_word`, `not_a_problem` |
| Flag from an AI check whose words can be changed | also `replace` |
| Anything already decided | `undo` only. To change a decision, undo it first |

- One request holds one action and a list of finding IDs. **Accept all and Undo all are lists too**, so exactly what the user left ticked is saved, in one step or not at all.
- For Undo all, the front end sends the accepted fixes and typed replacements. Rejected items and marked flags keep their decision, and can be undone one by one.
- An uncertain AI finding follows the same rules. `not_a_problem` counts as rejected in the existing review queue. `correct_in_word` and `replace` count as accepted. `undo` puts it back in the queue.

### How text is changed

- **Spaces.** The new space goes where the first replaced one was. If the gap is partly in a link or a tracked insertion, it goes in the ordinary text instead.
- **Typed text** is compared with the old words, and only the parts that differ change. Each new word takes the place and formatting of the word it replaces.
- **Two changes in one place.** If a typed replacement and a space fix would change the same characters, the second is refused and names the first. Changes that only touch are fine.
- A corrected file shows its changes as ordinary text, not as tracked changes.

## Tasks

### Task 1: Change text in a Word file without touching anything else

**Files**
- Create: `review/__init__.py`, `review/models.py`, `review/word_text.py`, `backend/tests/test_word_text.py`
- Modify: `parser.py` (use the shared `visible_runs`, no change in behaviour)

**Produces**

```python
class CannotEdit(Exception): ...             # the message is safe to show to the user

@dataclass(frozen=True)
class Character:
    value: str
    run: int                                 # which visible run of the paragraph
    element: CT_Text | None                  # None for a tab, line break or non-breaking hyphen
    offset: int                              # position inside the element
    container: Literal["plain", "link", "insertion", "other"]
    in_field: bool

def visible_runs(p) -> list[CT_R]            # every run except those in a tracked deletion
def characters(p, fields_open: int = 0) -> list[Character]
def open_fields(paragraphs) -> list[int]     # Word fields still open where each paragraph starts,
                                             # passed on below as fields_open
def cannot_edit(chars: list[Character]) -> str | None        # the reason, or None
def apply_edits(p, edits: list[TextEdit], fields_open: int = 0) -> None    # raises CannotEdit
def skeleton(p) -> bytes                     # the XML with all w:t text and xml:space removed
def corrected_docx(original: bytes, edits: list[TextEdit]) -> bytes
```

- `container` is `other` for anything except the paragraph itself, `w:hyperlink` and `w:ins`. That covers text boxes, moved text and content controls.
- `cannot_edit` gives a reason for a tab or line break, `other`, or a field. `apply_edits` also refuses to leave a link with no text.
- `apply_edits` works out every change from the text before the first one, so the order of edits does not matter.
- `corrected_docx` returns the original bytes when there are no edits. Otherwise it copies the zip and replaces only `word/document.xml`. Copy each `ZipInfo` before writing with it: writing changes the object, and the original can then no longer be read.

- [x] **1. Write the failing tests.** `B[ ]` is bold, `L[ ]` a link, `I[ ]` a tracked insertion, `·` an ordinary space and `°` a non-breaking one.

| Test | Before | After |
|---|---|---|
| `test_gap_across_bold` | `B[Section·][·4]` | `B[Section°][4]` |
| `test_gap_across_a_link` | `[see·]L[the site·][·now]` | `[see·]L[the site][·now]` |
| `test_gap_across_a_tracked_insertion` | `[pay·]I[·now]` | `[pay·]I[now]` |
| `test_one_space_becomes_two` | `B[ends.][·The]` | `B[ends.][··The]` |
| `test_two_edits_in_one_paragraph_in_any_order` | `Dr.··Smith paid.·It` | `Dr.°Smith paid.··It` |

| Test | Checks |
|---|---|
| `test_only_the_text_changes` | For each case above, `skeleton` is the same before and after |
| `test_characters_match_the_parser` | On all 40 samples and one document with a link, insertion, deletion, field, text box and tab: `"".join(c.value ...) == Paragraph.text` |
| `test_no_edit_in_fields_text_boxes_moved_text_or_controls` | Each gives `CannotEdit` with its own reason, also for a field that starts in an earlier paragraph |
| `test_a_link_is_never_emptied` | `CannotEdit` |
| `test_only_document_xml_changes` | Every other zip part has the same bytes, and the file opens |
| `test_no_edits_gives_the_original_bytes` | Equal bytes |

- [x] **2. Run** `pytest -q tests/test_word_text.py`. Expected: fail, because the module does not exist.
- [x] **3. Implement, run the full suite, then commit** `feat: change text in a Word file and keep its formatting`.

### Task 2: The document text with every finding placed

**Files**
- Create: `review/places.py`, `backend/tests/test_places.py`
- Modify: `review/models.py`

**Consumes:** `visible_runs` from Task 1.

**Produces**

```python
class ParagraphBlock(BaseModel):
    type: Literal["paragraph"] = "paragraph"
    index: int                               # the paragraph_index used by findings
    text: str
    heading_level: int | None
class PlaceholderBlock(BaseModel):
    type: Literal["table", "not_shown"]      # not_shown: other content the app does not read
    rows: int | None = None                  # tables only
    columns: int | None = None

def read_blocks(original: bytes) -> list[ParagraphBlock | PlaceholderBlock]     # text only, no fonts
def place_findings(text: str, findings: list[SavedFinding]) -> dict[int, Place] # one paragraph
def to_javascript(text: str, position: int) -> int
```

**How a finding is placed.** The first match wins.
1. Its saved position, for space findings.
2. The exact quote. Findings from the same check with the same quote take the first, second and later places in turn.
3. The quote with any spacing and either quote style, as the evidence check allows.
4. The whole paragraph, with `exact=False`. This covers deleted text and comments.

- [x] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_blocks_are_in_document_order` | Paragraph, 2 by 3 table, empty paragraph, content control, paragraph give `paragraph 0, table (2, 3), paragraph 1, not_shown, paragraph 2` |
| `test_block_text_matches_the_parser` | On all 40 samples, text and index equal `parse_docx` |
| `test_same_placeholder_twice_has_two_places` | `[INSERT] and [INSERT]` gives (0, 8) and (13, 21) |
| `test_quote_with_other_quote_marks_or_spacing_is_placed` | The quote `the "Fee"` is found in `the  “Fee”`, and the place covers the original characters |
| `test_deleted_text_highlights_the_whole_paragraph` | `exact` is `False`, from 0 to the end |
| `test_positions_count_like_javascript` | In `🙂 Section 4`, Python position 9 becomes 10. Without an emoji nothing changes. Slicing the UTF-16 text gives the same words |

- [x] **2. Run them.** Expected: fail.
- [x] **3. Implement, run the full suite, then commit** `feat: return the document text with every finding placed`.

### Task 3: Check a fix before offering it, and typed replacements

**Files**
- Create: `review/safety.py`, `review/typed_text.py`, `backend/tests/test_safety.py`, `backend/tests/test_typed_text.py`

**Consumes:** `characters`, `cannot_edit`, `apply_edits`, `skeleton` (Task 1), `Place` (Task 2), and `suggest` from both space checks.

**Produces**

```python
# safety.py
def space_edit(finding: SavedFinding) -> TextEdit | None      # None without a saved position
def moved(position: int, edits: list[TextEdit]) -> int        # where it is after the edits
def check_edits(p, edits: list[TextEdit], fields_open: int = 0) -> str | None    # the reason, or None
def check_fix(p, finding: SavedFinding, fields_open: int = 0) -> str | None

# typed_text.py
class TypedTextError(ValueError): ...                         # safe to show to the user
MAX_TYPED = 500
def cannot_type(p, place: Place, fields_open: int = 0) -> str | None
def typed_edits(text: str, finding: SavedFinding, place: Place, typed: str,
                document_type: DocumentType, is_heading: bool) -> list[TextEdit]
def final_text(text: str, place: Place, edits: list[TextEdit]) -> str    # the highlighted words afterwards
def overlap(a: TextEdit, b: TextEdit) -> bool
```

**`check_edits`** works on a copy of the paragraph and passes only if:
- the new text is exactly the old text plus the edits
- `skeleton` is unchanged
- every character outside the edits is still in the same run
- an edit with `spaces_only` replaces one or more spaces with one or more spaces

**`check_fix`** first confirms the right place: the paragraph text equals the saved `context`, and the quote surrounds the position.

**`typed_edits`**
1. Trim the ends. Refuse empty text, the same text, control characters, tabs, line breaks and more than 500 characters.
2. Split old and new into words, punctuation and gaps, and compare them with `difflib.SequenceMatcher(autojunk=False)`. All gaps count as equal, so existing spaces stay as they are.
3. When a changed part has the same number and kind of pieces on both sides, pair them. Otherwise it is one edit. Cut the shared start and end off each edit.
4. Set the spaces inside newly typed text by checks 1 and 2 (answer 2).
5. Refuse the text if the paragraph then has a space problem or placeholder it did not have before, and quote it.

**`cannot_type`** gives a reason when the place is not exact, when the quote appears more often than it has findings, or from `cannot_edit`.

- [x] **1. Write the failing tests for fixes.**

| Test | Checks |
|---|---|
| `test_good_fix_is_offered` | `None` for every space finding in the 30 dev samples, checked as `us`, and in the 5 cases of Task 1 |
| `test_fix_that_changes_a_word_is_not_offered` | Replacement `x`, an empty replacement, and a position over a letter each give a reason |
| `test_fix_in_the_wrong_place_is_not_offered` | Another `context`, or a position one character off |
| `test_moved_character_is_noticed` | A patched `apply_edits` that puts a letter in the next run gives a reason, although the text is right |
| `test_trying_600_fixes_is_fast` | Under 3 seconds of processor time, best of three |

- [x] **2. Write the failing tests for typed text.**

| Before | Quote | Typed | After |
|---|---|---|---|
| `[the·]B[Halberd][·Consulting Ltd]` | `Halberd Consulting` | `Halbert Consultants` | `[the·]B[Halbert][·Consultants Ltd]` |
| `[Hal]B[berd][·pays]` | `Halberd` | `Halbert` | `[Hal]B[bert][·pays]` |
| `[see·]L[section·5]` | `section 5` | `section 6` | `[see·]L[section·6]` |
| `see section°5 now` | `section°5` | `clause 7 and 8` | `see clause°7 and 8 now` |
| `under the terms` | `the terms` | `Section 4 and the terms` | `under Section°4 and the terms` |
| `I[the Provider][·pays]` | `the Provider` | `the Supplier` | `I[the Supplier][·pays]` |

| Test | Checks |
|---|---|
| `test_typed_text_that_is_not_allowed` | Each refusal in point 1 |
| `test_typed_text_that_creates_a_problem_is_refused` | `TBC` is refused with "placeholder" in the message |
| `test_typing_is_not_possible_here` | Repeated quote, deleted text, field, text box and tab each give a reason |
| `test_final_text_can_be_typed_again` | Typing the final text gives the same edits, for every row above |
| `test_overlap` | Same characters: yes. Touching: no. Two insertions at one point: yes |

- [x] **3. Run them.** Expected: fail.
- [x] **4. Implement, run the full suite, then commit** `feat: check each fix first and accept typed replacements`.

### Task 4: Keep the original file and the history

**Files**
- Create: `review/stores.py`, `backend/tests/test_stores.py`
- Modify: `storage.py`, `config.py`, `.gitignore` (add `backend/uploads/`), `README.md` (uploads are kept, so the app must not be put online)

**Produces**

```python
class HistoryChanged(Exception): ...

class OriginalStore(Protocol):                                # S3 later
    def save(self, run_id: str, data: bytes) -> None          # FileExistsError if already there
    def read(self, run_id: str) -> bytes | None

class RunStore(Protocol):                                     # DynamoDB later
    def load(self, run_id: str) -> CheckedRun | None
    def history(self, run_id: str) -> list[HistoryEntry]      # oldest first
    def add(self, run_id: str, entry: HistoryEntry) -> None   # HistoryChanged if the number is taken

class FolderOriginalStore: ...    # <folder>/<run_id>.docx; the ID must be a UUID
class SqliteRunStore: ...         # wraps a connection

# config.Storage: def uploads(self) -> Path      the folder "uploads" next to the database
# storage.py: def add_history(conn, run_id, entry) -> None
```

```sql
CREATE TABLE IF NOT EXISTS history (
    run_id TEXT NOT NULL REFERENCES runs(run_id), number INTEGER NOT NULL, action TEXT NOT NULL,
    finding_ids TEXT NOT NULL, text TEXT, reviewer TEXT NOT NULL, at TEXT NOT NULL,
    PRIMARY KEY (run_id, number));
```

- **Ready for AWS:** every call names the run, one click is one record, and the taken number maps to a DynamoDB conditional write. No path or SQL leaves these classes.
- `save` opens the file with mode `xb`, so an original cannot be overwritten. The folder is readable by its owner only.
- `add_history` also updates `reviews` and the run status for queued findings, in the same transaction. `record_decision`, used by Streamlit and `POST /findings/{id}/review`, adds a history entry in the same way. The two views never disagree.
- Older databases get the new table when they are opened.

- [x] **1. Write the failing tests.** Those on the interfaces take the store from a fixture, so S3 and DynamoDB versions can be added to it later.

| Test | Checks |
|---|---|
| `test_original_is_saved_once` | `read` returns the same bytes, a second `save` fails, and the bytes are still the same |
| `test_unknown_or_unsafe_run_id` | An unknown ID gives `None`, and `../x` is never used as a path |
| `test_history_keeps_every_entry_in_order` | Name, time, typed text and finding IDs come back, also after opening the database again |
| `test_same_number_twice_is_refused` | Two connections add number 1: one succeeds, the other gets `HistoryChanged`, one entry is saved |
| `test_queued_finding_agrees_in_both_places` | Each action updates the review queue and run status as in the design. `undo` puts it back |
| `test_old_review_endpoint_is_in_the_history` | `record_decision` adds one entry with the name |
| `test_older_database_still_opens` | The old database from `test_positions.py` works and has an empty history |

- [x] **2. Run them.** Expected: fail.
- [x] **3. Implement, run the full suite, then commit** `feat: keep the original file and a history of decisions`.

### Task 5: Accept, reject, type and undo

**Files**
- Create: `review/decisions.py`, `review/service.py`, `backend/tests/test_decisions.py`
- Modify: `review/models.py`

**Consumes:** everything above.

**Produces**

```python
# models.py
class ReviewFinding(BaseModel):              # what the screen needs for one finding
    id: int
    skill: str
    severity: str
    quote: str
    issue: str
    suggested_fix: str
    uncertain: bool                          # from the review queue
    paragraph_index: int
    start: int
    end: int
    exact: bool
    kind: Literal["fix", "flag"]
    after: str | None                        # the quote after the fix
    reason: str | None                       # why no fix is offered, or why typing is not possible
    actions: list[Action]
    conflicts_with: list[int]
    decision: Decision | None                # action, text, reviewer and time
class Review(BaseModel):
    run_id: str
    document: str
    blocks: list[ParagraphBlock | PlaceholderBlock]
    findings: list[ReviewFinding]
    fixes_per_check: dict[str, int]          # undecided fixes, for the Accept all question
class DecisionRequest(BaseModel):
    action: Action
    finding_ids: list[int]                   # at least one, no repeats
    reviewer: str                            # 1 to 100 characters after trimming
    text: str | None = None                  # needed for "replace" with one finding, refused otherwise

# decisions.py
class DecisionRefused(Exception): finding_ids: list[int]
def current(history: list[HistoryEntry]) -> dict[int, HistoryEntry]     # after undos

# service.py
class RunNotFound(Exception): ...
class ReviewUnavailable(Exception): ...
class ReviewService:
    def __init__(self, runs: RunStore, originals: OriginalStore, now: Callable[[], datetime]): ...
    def review(self, run_id: str) -> Review
    def preview(self, run_id: str, finding_id: int, text: str) -> str       # the final text, nothing is saved
    def decide(self, run_id: str, request: DecisionRequest) -> Review
    def history(self, run_id: str) -> list[HistoryEntry]
    def accepted_edits(self, run_id: str) -> list[TextEdit]
```

- `decide` checks every ID first and saves one entry, or saves nothing. It checks again that each fix is safe and that nothing overlaps.
- For a typed replacement, the history keeps the final text that `preview` showed, not the raw typing.
- A fix that overlaps an accepted change loses `accept` from its `actions`, so Accept all leaves it out.
- `ReviewUnavailable` covers a refused file, a run without choices, and a run with no saved original: "This document was checked before fixes could be approved. Upload it again."

- [x] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_each_item_offers_the_right_actions` | One case per row of the decision table |
| `test_accept_all_with_one_unticked` | 3 of 4 IDs give one entry, and the fourth stays undecided |
| `test_accept_all_is_all_or_nothing` | A list with a flag in it is refused, names the flag, and saves nothing |
| `test_undo_in_any_order` | Accept A, B and C, then undo B. A and C still apply |
| `test_undo_all_for_one_check` | The other check's fixes stay accepted |
| `test_decided_item_must_be_undone_first` | A second decision is refused |
| `test_typed_replacement_and_undo` | It gives edits, `undo` removes them, and the history has both |
| `test_preview_shows_the_final_text_and_saves_nothing` | `clause 7` gives `clause°7`, the history stays empty, and `decide` saves the same text |
| `test_only_ai_checks_can_be_typed` | `replace` on a placeholder flag is refused |
| `test_overlapping_changes_are_refused` | A typed text that removes a gap with an accepted fix names that fix. Without an overlap both apply |
| `test_broken_fix_becomes_a_flag_with_a_reason` | A saved replacement `x` gives `kind="flag"`, and `accept` is refused |
| `test_run_that_cannot_be_reviewed` | The three `ReviewUnavailable` cases, and `RunNotFound` |

- [x] **2. Run them.** Expected: fail.
- [x] **3. Implement, run the full suite, then commit** `feat: accept, reject, type and undo changes`.

### Task 6: The corrected document and its three checks

**Files**
- Modify: `review/safety.py`, `review/service.py`
- Create: `backend/tests/test_corrected_document.py`

**Produces**

```python
# safety.py
def same_words(original: bytes, corrected: bytes, edits: list[TextEdit]) -> list[Problem]
def same_document(original: bytes, corrected: bytes, edits: list[TextEdit]) -> list[Problem]
def checklist_again(corrected: bytes, edits: list[TextEdit], findings: list[SavedFinding],
                    choices: CheckChoices) -> list[Problem]
# service.py
def corrected(self, run_id: str) -> tuple[Result, bytes | None]      # None when blocked
```

| Check | How |
|---|---|
| Same words | For each paragraph, apply the edits to the original text and compare exactly. A space fix must also replace spaces with spaces, which catches one that changes a word |
| Same document | The corrected file opens. Paragraph and table counts match. XML outside the edited paragraphs is identical, and inside them `skeleton` and the run of every unchanged character match. All other zip parts are identical |
| Checklist again | Run the rule checks on the corrected copy and compare with the saved rule findings, moved to their new positions. Space findings are compared by place and replacement, others by check, paragraph and issue without spaces |

- The fix that caused a problem is the one whose edit covers the first difference, otherwise the nearest one in the same paragraph. If the paragraph has none, `finding_id` is empty and the message says that no accepted fix explains it.
- If building the file fails, the result is `blocked` with a `same_document` problem.
- `ready` needs no problems, nothing undecided and no check that failed to run. A missing AI check therefore gives `draft`. Dismissed and blocked AI findings need no decision.

- `scripts/correct_one.py` writes a corrected copy from the command line, so the file can be opened in Word before the API exists.

- [x] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_accept_all_on_a_sample` | On one dev sample of each kind, for `us` and `european`: no problems, and the saved original has the same bytes |
| `test_accept_all_then_undo_all` | The download has the same text and formatting as the original, and the same bytes |
| `test_undo_one_of_two_fixes_in_a_paragraph` | The other fix is still in the corrected file |
| `test_fixes_next_to_each_other` | `Dr. Smith (a) the` becomes `Dr.°Smith (a)°the`, and each fix also works without the other |
| `test_original_file_is_never_changed` | The uploaded file and the saved original have the same bytes before and after accept, download and undo |
| `test_bold_link_and_insertion_survive` | One document with a fix across each. Runs, link target and insertion author are the same |
| `test_changed_word_blocks_the_download` | An `accept` for a broken fix, added straight to the store, gives `blocked` with paragraph, place, original text, new text and finding ID |
| `test_lost_bold_blocks_the_download` | A patched `corrected_docx` that removes one `w:b` gives a `same_document` problem |
| `test_new_problem_blocks_the_download` | A typed change to a numbered heading that breaks the numbering gives a `checklist_again` problem with its finding ID. After `undo` the result is not blocked |
| `test_fix_that_is_still_needed_blocks_the_download` | A patched builder that skips one accepted edit |
| `test_placeholder_with_a_fixed_double_space_is_not_new` | `[INSERT  DATE]` with the space fix accepted is not blocked |
| `test_ready_draft_and_blocked` | Undecided flag: draft. All decided: ready. All decided but an AI check did not run: draft, naming it. No findings at all: ready |
| `test_correct_in_word_is_listed` | The marked flags are in `correct_in_word` |

- [x] **2. Run them.** Expected: fail.
- [x] **3. Implement, run the full suite, then commit** `feat: build the corrected document and check it`.

### Task 7: The API

**Files**
- Modify: `api.py`, `backend/tests/test_api.py`, `README.md`, `docs/decisions/README.md`
- Create: `api_errors.py`, `api_positions.py`, `word_file.py`, `backend/tests/test_word_file.py`, `backend/tests/test_review_api.py`, `docs/decisions/0004-change-text-in-place.md`

**Produces**

| Endpoint | Returns |
|---|---|
| `GET /runs/{run_id}/review` | `Review` |
| `POST /runs/{run_id}/preview` | The final text for one typed replacement. Nothing is saved |
| `POST /runs/{run_id}/decisions` | `Review` after the decision |
| `GET /runs/{run_id}/history` | `list[HistoryEntry]` |
| `GET /runs/{run_id}/result` | `Result` |
| `GET /runs/{run_id}/corrected` | The `.docx`, named `<name> (corrected).docx`, or 409 when blocked |

| Status | When |
|---|---|
| 404 | Unknown run |
| 409 | Review not available, decision refused (with `finding_ids`), or `HistoryChanged`: "Someone else changed this document at the same moment. Try again." |
| 422 | Badly formed request or typed text that is not allowed |

- `POST /check` saves the original after the run is saved, unless the file was refused.
- `api_positions.py` converts every position with `to_javascript`, including `Problem` and the three existing endpoints. It uses the paragraph text, or `context` for saved findings.

- [x] **1. Write the failing tests.**

| Test | Checks |
|---|---|
| `test_review_and_download` | Upload, accept all, mark the flags, get the result, download. The file opens and has the corrected text |
| `test_positions_work_in_javascript` | With an emoji before a finding, slicing the UTF-16 text by `start` and `end` gives the quote in `/review`, `/check` and `/runs/{id}` |
| `test_blocked_download_says_why` | 409 with the reason and the finding ID. The place and both texts are in `GET /runs/{run_id}/result` |
| `test_status_codes` | One case per row above |
| `test_file_name_with_accents_and_quotes` | The download works and the name is kept |
| `test_refused_upload_is_not_kept` | The uploads folder is empty |
| `test_logs_hold_no_document_or_typed_text` | After the whole flow, `runs.jsonl` and the captured log contain neither |

- [x] **2. Implement, then run the full suite.** `test_api.py` changes only if a test needs the converted positions.
- [x] **3. Try it for real.** Start the API with `DOCQA_DB_PATH` and `DOCQA_LOG_DIR` in a temporary folder and no API key. Upload a made-up document with bold text, a link, a tracked change and a table. Accept all, undo one, download. **The owner opens the file in Word**, because python-docx opening it does not prove that Word will. Without a key, typed replacements are covered by tests only. Record this in the pull request.
- [x] **4. Update the documents.** `README.md`: the endpoints, and the status table. Decision record 0004: why text is changed in place, and what cannot be fixed because of it.
- [x] **5. Commit** `feat: review and download through the API`. Not pushed. Open the pull request only when the owner asks.

  Done on 26 December 2026, as a European document without an API key. It had bold text, a link, a tracked insertion, an emoji and a table. The review gave nine fixes and two flags, all highlighted in the right place. After Accept all and one Undo, the result was Draft and the download had the other eight fixes. Bold, the link and the insertion were kept, the original was unchanged, and the logs held no document text.

## Answers from the owner

Given on 26 December 2026, when approving this plan.

1. **Deleting documents** is a small pull request of its own, straight after this one. Until then, the README says that the app keeps uploaded files and must not be put online.
2. **Spaces in typed text** are set by the app, by the rules for the document type. The user sees the final text before confirming. Typed text cannot be empty, and has at most 500 characters.
3. **How it is built:** in one session, without subagents or a separate review.

## Known limits after this step

- **Cross-references made with Word's own feature cannot be typed over.** Word would restore the old text at its next update. They can be marked "correct in Word". The same goes for text in text boxes, content controls and moved text.
- A typed word that replaces a word with mixed formatting, and shares no letters with it at the start or end, takes the formatting of its first letter.
- The AI checks do not run on the corrected copy, so a typed replacement is not checked for meaning.
- Each result and download parses the corrected file again: about 3 seconds for 500 paragraphs with 4 runs each. The backend audit (finding 3) has the fix for slow parsing. Do it before hosting.
- A digital signature in the original is no longer valid in the corrected copy.
- The reviewer's name is whatever is typed, until there is a sign-in.

## Problems we hit

- **Memory:** every document opened with python-docx kept about 5 MB until Python's garbage collector ran. The app had always done this, but each review request opens several documents, so 50 results took the API from 112 MB to about 1,200 MB, and the full test suite ran out of memory in Task 7. `word_file.py` now frees a document as soon as it has been read. The API stays at 116 MB after 100 results, and `test_word_file.py` checks it.
- **Task 3:** the speed test tried 3,000 fixes and took 2 to 4 seconds, depending on how busy the machine was, against a limit of 3. It now tries 600 with the same limit.
- **Task 5:** with 2,800 fixes in 400 paragraphs, "Accept all" took 9.6 seconds. Fixes that already have a decision are no longer tried again, which brought it to 4.4. The download checks take 4.6 seconds on the same document. Normal documents have far fewer fixes.
- **Task 6:** the two whole-file checks run first. The checklist runs again only when both pass, because its results mean nothing for a damaged file.
- **Task 7:** the owner asked that errors never contain document text or file paths. Four existing answers did: a refused upload showed the server's temporary path, a badly formed request was repeated back, a failed AI check could quote the document, and a file named `..` or with a very long name gave a bare server error. All are fixed. A blocked download now gives only the reason, and the texts are in the result. A failed AI check gives only the kind of error, so the server's own message, such as "model not found", is no longer saved.
