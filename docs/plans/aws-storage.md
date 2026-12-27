# Storage, deletion and access for AWS: plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task, in one session without subagents. Steps use checkbox (`- [ ]`) syntax for tracking.

Spec: [../architecture/02-ecs-fargate.md](../architecture/02-ecs-fargate.md), the code changes in [../architecture/comparison.md](../architecture/comparison.md#code-changes-every-option-needs), and the owner's requests of 27 December 2026. The owner confirmed the same day that these are the spec. Screens: [Upload](../design/screens/Main.dc.html) and [Download](../design/screens/Download.dc.html).
Status: Approved by the owner, 27 December 2026. All five tasks are merged. The hosting continues in [../specs/aws-hosting.md](../specs/aws-hosting.md).

**Goal:** the app can keep its data on AWS, delete it on time, check long documents without a long web request, and let in only people with the access code.

**Architecture:** the two storage interfaces in `review/stores.py` each get a second version, S3 and DynamoDB, and one setting chooses the pair. A check runs as a FastAPI background task in the same container, and the page asks for its status. Small pure functions decide what may be shown, and one function deletes, so the rules are the same on a laptop and on AWS.

**Tech stack:** as today, plus `boto3` and, for tests only, `moto`.

## Global constraints

- Five tasks, five pull requests into `develop`, in this order. The owner merges them. This file and Task 1 are on `feature/aws-storage`, so they go in with the first pull request.
- Tests first. Each test is seen to fail before the code is written.
- Tests never reach AWS and never use a real AWS login. They use `moto` with made-up keys.
- `DOCQA_STORAGE` is `local` (the default) or `aws`. With `aws`, `DOCQA_BUCKET` and `DOCQA_TABLE` name the bucket and the table. **"Online" in this plan means `aws`.**
- Document text means: the file, the file name, the quotes and other text of a finding, and the typed text. It is never logged.
- Text is kept for 24 hours after upload. Status, counts and decisions are kept for 30 days.
- The checks, prompts, safety checks and evaluation results do not change. `test_eval.py` passes unchanged.
- Every AWS call has a time limit: 5 seconds to connect, 10 to read, at most 3 attempts.
- `docs/known-limits.md` and `KNOWN_LIMITS` in `review/help.py` change together, because a test compares them.
- Before every commit: `ruff check --no-cache .` and `pytest -q` in `backend/`. When the page changes, also `npm run lint`, `npm test` and `npm run build` in `frontend/`.

## Measured before planning

- All 1,210 backend tests pass today, in 96 seconds.
- A made-up document of 2,000 paragraphs gave 16,000 findings. They are 8.3 MB as plain records and 238 KB compressed. One DynamoDB record holds at most 400 KB, so findings are saved **compressed and in pieces**, not one record each.
- One "Accept all" of 16,000 findings is 98 KB, so a decision fits in one record.
- On a normal stop, uvicorn waits for a running background task and then stops. Tried with a 5-second task. So "let a running check finish" needs no code of ours.
- The corrected file is downloaded with a plain link, which cannot send a header. That is why the access code ends up in a cookie.
- By default uvicorn believes an `X-Forwarded-For` header on requests from the same computer. For the real direct address it must run with `--no-proxy-headers`.
- This laptop holds 13 documents. None was older than 24 hours on 27 December 2026.

## Where the owner's extra points are covered

| Point | Where |
|---|---|
| Deletion removes the file, name, findings, quotes and typed text, also in the history | Task 4: `delete_document`, `test_delete_leaves_no_text`, for both "Delete now" and the 24 hours |
| ... the logs | Task 4: `test_the_logs_never_have_text`. New lines have no file name, and old local lines lose theirs |
| ... saved check results | Tasks 2 and 4: they are the `TEXT#FINDINGS` records. The corrected copy is never saved |
| ... a half-finished check | Task 4: `test_delete_during_a_check`. No more text goes to the AI, the result is thrown away and the working file is removed, also one left by a crash |
| A document opens only with its address | Task 2: `test_no_address_gives_away_a_document`. The list `GET /runs` is removed, and run IDs are random and cannot be guessed |
| S3 deletes but DynamoDB fails, or the other way round | Task 4: "One way to delete" and `test_a_half_failed_delete` |

## If the server restarts during a check

| What happens | What the user sees |
|---|---|
| A normal release | The old container finishes the check, for up to 120 seconds. The page keeps asking, the new container answers, and it opens the document |
| A crash, or a check that needs longer than that | The check is lost. Ten minutes after it started, the page says that it stopped and offers **Check again**. The file is still stored, so there is no new upload |
| Ctrl+C on a laptop | The app finishes the check, then stops. It answers nothing in the meantime, so the page tries for a minute and then has a **Try again** button. A second Ctrl+C stops it at once, and then it is as after a crash |

## Files

| File in `backend/src/docqa/` | Change |
|---|---|
| `review/stores.py` | The interfaces, the local versions, and the functions that choose a version |
| `review/aws_stores.py` | **New.** `S3OriginalStore` and `DynamoRunStore`. The only file that imports `boto3` |
| `review/report.py` | **New.** Pure: builds the report and the `CheckedRun` from a saved run, for both versions |
| `review/state.py` | **New.** Pure: is a run being checked, ready, failed, refused or gone |
| `review/deletion.py` | **New.** The one way to delete a document, and the work that deletes what is due |
| `checker.py` | **New.** Runs one check in the background and saves its result |
| `access.py` | **New.** The access code, its cookie and the limit on wrong tries |
| `api_access.py` | **New.** Asks for the code before anything else, and answers `/access` |

## The DynamoDB table

Partition key `run_id`, sort key `part`. `expires_at` is the time for AWS's own deletion, in seconds.

| `part` | Holds | Expires after |
|---|---|---|
| `RUN` | Status, times, choices, counts, `has_text`, and the run log without the file name | 30 days |
| `FACTS#001`… | Per finding: number, check, route, severity, confidence, paragraph number | 30 days |
| `DECISION#00001`… | Number, action, finding numbers, reviewer, time | 30 days |
| `TEXT#NAME` | The file name | 24 hours |
| `TEXT#FINDINGS#001`… | Per finding: quote, issue, suggestion, paragraph text, replacement, positions, block reason | 24 hours |
| `TEXT#DECISION#00001`… | The typed text of one decision | 24 hours |

`FACTS` and `TEXT#FINDINGS` are gzipped JSON, cut into pieces of 300,000 bytes. In S3 each file is `<run_id>.docx`.

One more partition, `run_id = "TO-DELETE"`, has one record per document that still has text, with `part` = its run ID and `due` = when to delete it. The app finds what is due with one query and never scans the table. SQLite has the same as a table `to_delete`.

---

### Task 1: Limits on the AI checks

Branch `feature/aws-storage`, as the owner decided. First request, item 5, plus the total time limit that Task 3 relies on.

**Files:** `config.py`, `config.yaml`, `llm_client.py`, `pipeline.py`, `display.py`, `review/help.py`, `docs/known-limits.md`, `frontend/src/lib/help.ts`. Tests: `test_llm_skills.py`, `test_display.py`, `test_api.py`.

**Produces:**
- `LLMSettings.longest_document -> int`, a property: `max_paragraphs_per_fetch * (max_tool_turns - 1)`, which is 420
- `LLMSettings.max_seconds_per_document: float = 300`
- `CheckTimeExceeded(CallBudgetExceeded)`, raised by `LLMClient.call` before a request that would start too late. `LLMClient` gets `clock: Callable[[], float] = time.monotonic`

- [x] **Step 1: Write the failing tests**

```python
def test_a_document_that_is_too_long_never_reaches_the_ai():
    # 421 made-up paragraphs; the client's FakeBackend has no replies
    findings, failed = run_llm_skills(document_of(421), client, Settings())
    assert findings == [] and client.attempts == 0
    assert set(failed) == set(LLM_SKILLS) and all("too long" in reason for reason in failed.values())

def test_420_paragraphs_still_reach_the_ai():
    run_llm_skills(document_of(420), client, Settings())
    assert client.attempts == 3  # one empty report for each check

def test_reason_for_the_user():
    assert ai_checks_not_run(dict.fromkeys(LLM_SKILLS, "too long: 421 paragraphs, limit 420")) == [
        "Defined terms, cross-references and party names were not checked, "
        "because the document is too long for the AI checks."]

def test_a_slow_check_stops_and_gives_what_it_has():
    # the clock jumps 301 seconds during the first check
    findings, failed = run_llm_skills(document_of(3), slow_client, Settings())
    assert set(failed) == {"cross_references", "party_names"}
```

- [x] **Step 2:** Run `pytest -q tests/test_llm_skills.py tests/test_display.py`. The new tests fail.
- [x] **Step 3:** Build it. The length is checked in `run_llm_skills`, after the "no client" case. New lines in `PLAIN_REASONS`: `("too long", "the document is too long for the AI checks")` and `("out of time", "the AI checks took too long")`. The rule checks still run and the result stays Draft, as for any check that did not run.
- [x] **Step 4:** Add an API test: an upload of 421 paragraphs answers 200 with the sentence above in `not_checked`.
- [x] **Step 5:** New text for the known limit "Long documents": "A document can have 2,000 paragraphs, but the three AI checks run only up to 420. For a longer one the page says that it is too long for the AI checks. Long documents with many fixes also take several seconds at each step." Add the same advice (split the document) to the messages in `help.ts`.
- [x] **Step 6:** Run all checks and commit: `feat: say when a document is too long for the AI checks`.

---

### Task 2: One storage interface, with S3 and DynamoDB

Branch `feature/storage-on-aws`. First request, item 1. The page does not change, and `/check` still waits.

**Files:** `review/stores.py`, `review/aws_stores.py`, `review/report.py`, `review/models.py`, `review/service.py`, `storage.py`, `run_logging.py`, `sample.py`, `api.py`, `config.py`, `requirements.txt`, `scripts/correct_one.py`. Tests: `conftest.py`, `test_stores.py`, `test_api.py`, `test_review_api.py`, `test_sample.py`, `test_frontend.py`. Docs: `README.md`, `docs/decisions/0009-keep-document-text-apart.md`.

**Produces:**

```python
class RunRecord(BaseModel):        # review/models.py
    run_id: str
    uploaded_at: str               # ISO 8601, UTC
    check_started_at: str
    status: str                    # checking, failed, rejected_input, needs_review, final
    document: str | None           # None: the text is deleted
    choices: CheckChoices | None
    log: RunLog | None             # None until the check has finished
    findings: list[StoredFinding]  # every route. SavedFinding plus block_reason
    history: list[HistoryEntry]    # oldest first

class OriginalStore(Protocol):     # save and read stay as they are
    def delete(self, run_id: str) -> None: ...  # no error if there is no file

class RunStore(Protocol):
    def start(self, run_id: str, document: str, choices: CheckChoices | None, now: str) -> None: ...
    def finish(self, run_id: str, started: str, log: RunLog, report: Report) -> bool: ...
    def record(self, run_id: str) -> RunRecord | None: ...
    def add(self, run_id: str, entry: HistoryEntry) -> None: ...  # HistoryChanged, as today

def open_originals(settings: Settings) -> OriginalStore: ...      # review/stores.py
@contextmanager
def open_runs(settings: Settings) -> Iterator[RunStore]: ...

def checked_run(record: RunRecord) -> CheckedRun: ...             # review/report.py
def report_of(record: RunRecord) -> dict: ...                     # what run_report gives today
def status_after(record: RunRecord, entry: HistoryEntry) -> str: ...  # needs_review or final
```

`finish` saves only if the run is still `checking` and its `check_started_at` is `started`. Otherwise it saves nothing and gives `False`.

- [x] **Step 1: Make a real AWS login impossible in tests.** In `conftest.py`, an automatic fixture for every test sets `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN` to `testing`, `AWS_DEFAULT_REGION` to `eu-west-2`, `AWS_CONFIG_FILE` and `AWS_SHARED_CREDENTIALS_FILE` to `/dev/null` and `AWS_EC2_METADATA_DISABLED` to `true`, and removes `AWS_PROFILE`. A test asserts that `boto3.Session().get_credentials().access_key == "testing"`.
- [x] **Step 2: Run the storage tests on both versions.** A fixture `storage_settings` with `params=["local", "aws"]` gives a `Storage`. For `aws` it opens `mock_aws()` and creates the bucket and the table. The fixtures in `test_stores.py`, `test_api.py`, `test_review_api.py` and `test_sample.py` use it. Tests about folders, SQLite files or older databases stay local. Then add:

```python
def test_a_run_comes_back_as_it_was_saved(runs, finished): ...
    # all four routes, the choices, the log, and positions with "\u00a0" and an emoji

def test_two_people_at_the_same_moment(runs, run_id): ...  # as today, now on both versions

def test_many_long_findings(runs):
    # 3,000 findings on paragraphs of random made-up words, so that they compress badly
    assert runs.record(RUN).findings == expected  # for aws, also: more than one TEXT#FINDINGS record

def test_a_late_result_is_thrown_away(runs):
    runs.start(RUN, "a.docx", CHOICES, "2026-12-27T10:00:00+00:00")
    assert runs.finish(RUN, "2026-12-27T09:00:00+00:00", log, report) is False
    assert runs.record(RUN).status == "checking"

def test_text_is_kept_apart_from_what_stays(aws_table, finished):
    kept = [item for item in aws_table.items() if not item["part"].startswith("TEXT#")]
    for secret in ("made-up.docx", "Purchaser", "the Supplier"):  # name, quote, typed text
        assert secret not in unpacked(kept)  # unpacked: every value, with gzip undone
    # expires_at is 24 hours after upload for TEXT#, and 30 days for the rest

def test_no_address_gives_away_a_document(api):
    run_id = upload(api)
    assert api.get("/runs").status_code == 404
    for address in ("/health", "/help", "/openapi.json", UNKNOWN, f"{UNKNOWN}/review"):
        assert run_id not in api.get(address).text
    assert uuid.UUID(run_id).version == 4  # random
```

- [x] **Step 3:** Run them. They fail.
- [x] **Step 4: Local version.** Move the report out of `storage.run_report` into `report_of`, and keep `run_report` as a short call to it, so other tests stay as they are. Whether an uncertain finding was accepted follows from the history. SQLite gets the column `check_started_at`, added to older databases the way the finding columns were. `runs.timestamp` is the upload time.
- [x] **Step 5: AWS version.** Use boto3 clients, not resources, because clients can be shared between threads.
  - `save` in S3 uses `IfNoneMatch="*"`, so a second save gives `FileExistsError`.
  - `finish` and `add` are each one `TransactWriteItems`: everything is saved or nothing.
  - `record` is one consistent `Query` over all its pages. An ID that is not a UUID gives `None`, so `TO-DELETE` is never opened as a run.
  - Finding numbers count from 1 within a run. SQLite keeps its own numbering.
- [x] **Step 6: Remove the list of runs:** `GET /runs` in `api.py` and `storage.list_runs`. Tests that used it ask for the run by its ID.
- [x] **Step 7: Use the interface everywhere.** `check_document_run(path, settings, client, run_id, choices) -> tuple[Report, RunLog]` in `run_logging.py` checks without saving. `check_and_log` stays for the scripts and the sample and calls `start`, `check_document_run` and `finish`. `api.py` no longer imports `sqlite3` or `storage`, and `/check` saves the original before the check. With `DOCQA_STORAGE=aws` and no bucket or table name, the app refuses to start and says which one is missing.
- [x] **Step 8:** Pin `boto3==1.45.8`, and `moto[dynamodb,s3]==5.2.7` under testing. Confirm that both install and run on the Python in use (3.14).
- [x] **Step 9:** Write decision 0009: text apart from facts, and compressed pieces instead of one record per finding. Run all checks and commit: `feat: keep runs in DynamoDB and files in S3 when chosen`.

---

### Task 3: Checks that run in the background

Branch `feature/background-check`. First request, item 3.

**Files:** `checker.py`, `review/state.py`, `review/stores.py`, `review/aws_stores.py`, `review/service.py`, `api.py`, `api_errors.py`, `config.py`. Page: `api/client.ts`, `types/api.ts`, `pages/UploadPage.tsx`, `pages/ReviewPage.tsx`, `components/Opening.tsx`, `lib/help.ts`. Tests: `test_state.py`, `test_background_check.py`, the page tests.

**Produces:**

```python
State = Literal["checking", "ready", "failed", "refused"]                 # review/state.py
CHECK_LIMIT = timedelta(minutes=10)
def state_of(record: RunRecord, now: datetime) -> State: ...              # failed after CHECK_LIMIT, nothing is written

def run_check(run_id: str, started: str, settings: Settings, client: LLMClient | None) -> None: ...  # checker.py

# RunStore gains:
def restart(self, run_id: str, last_start: str, now: str) -> bool: ...    # False if someone was first
def fail(self, run_id: str, started: str) -> None: ...
```

| Address | Answer |
|---|---|
| `POST /check` | 202 `{"run_id"}`. A wrong file type, a file that is too large or not a real `.docx` still gives 400 at once, with today's message. Nothing is saved then |
| `GET /runs/{id}/status` | `{"state", "message"}`. The message is set for `failed` and `refused` |
| `POST /runs/{id}/check` | Check again, without an upload. 202, or 409 unless the state is `failed` |
| Every other `/runs/{id}/...` | 409 "This document is still being checked." or the message for a failed check |

- [x] **Step 1: Write the failing backend tests.** `TestClient` finishes background tasks before it gives the answer, so most existing tests only need to read the report from `/runs/{id}`.

```python
def test_state_after_ten_minutes():
    assert state_of(checking_since("10:00:00"), at("10:09:59")) == "checking"
    assert state_of(checking_since("10:00:00"), at("10:10:01")) == "failed"

def test_check_answers_before_the_check_starts(api, monkeypatch): ...
    # run_check is replaced by a recorder: 202, the state is "checking", the file is already saved
def test_review_during_a_check_says_so(api): ...            # 409 on review, decisions, result, corrected
def test_check_again_needs_no_upload(api): ...              # failed -> 202 -> ready, with the same run ID
def test_two_people_press_check_again(runs): ...            # restart gives True once, then False
def test_an_unexpected_error_marks_the_run_failed(api, caplog): ...
    # the log has the run ID and the type of error, and not the text of the error
def test_a_document_refused_while_reading_keeps_no_file(api): ...  # 2,001 paragraphs: "refused", file gone
```

- [x] **Step 2:** Run them, see them fail, then build it with FastAPI's `BackgroundTasks`. `run_check` opens its own store, reads the original from the store, and never raises. It works on a copy in `<working folder>/<run_id>/`, which it removes at the end. The working folder is `checking/` beside `uploads/` on a laptop, and in the container's temporary folder online.
- [x] **Step 3: Write the failing page tests.** The Upload page goes to the review address as soon as `/check` answers. The Review page asks for the status every 2 seconds and shows "Checking your document" in a card, with a moving bar and a **Copy link** button. It keeps asking for 60 seconds without an answer, says "Trying to reach the server again…" after about 6, and then has a **Try again** button. An answer from 400 to 499 stops it at once. `failed` shows the message and a **Check again** button. `refused` shows the message.
- [x] **Step 4:** Build it. Only `client.ts` knows the new addresses: `checkDocument`, `whenReady(runId)`, `checkAgain(runId)`. The time limit for an upload is 2 minutes.
- [x] **Step 5: Try the restart for real.** Start the app with a temporary database and a made-up 5-second check. Stop it with SIGTERM during the check, start it again, and the document is ready. Repeat with SIGKILL and a start time of 11 minutes ago: **Check again** works. Write both results in the pull request.

  Done on 27 December 2026, on another port, without an API key and with a temporary database. `/check` answered after 0.02 seconds both times.

  | Stopped with | Result |
  |---|---|
  | SIGTERM, 1 second into the check | The server finished the check and stopped after 4.1 seconds. After the start the document was `ready`, its review opened, and no working copy was left |
  | SIGKILL, 1 second into the check | After the start the run was still `checking`, and **Check again** gave 409. With a start time of 11 minutes ago it was `failed`, and `/review` gave 409. **Check again** gave 202 with the same run ID, a second press gave 409, and 7 seconds later the document was `ready` with 8 findings |

  This was tried through the API. The owner then tried it in a browser, with the crash, and asked for the four changes below.
- [x] **Step 7: After the owner's try** (27 December 2026).
  - ruff knows that `docqa` is our own package, and the checks run it without its cache.
  - The page waits for 60 seconds without an answer instead of five failed requests, and **Try again** goes on waiting.
  - The waiting is a white card. The bar stands still with "reduce motion", and shows no percentage because nobody knows it.
  - Both messages with a button are in the same card.

  Tried in Chrome on another port, with a temporary database, at the size of a phone and with the keyboard. After SIGKILL the page said "Trying to reach the server again…" after 8 seconds and gave up after 62. **Try again** went on waiting, and with a start time of 11 minutes ago **Check again** opened the document. The text for a screen reader was added to the page once. No real screen reader was used.
- [x] **Step 6:** Replace the known limit "Keep the page open during a check" with "A check can be lost": "If the server stops during a check, the page says so after at most 10 minutes. Press Check again. You do not have to upload the document again." Run all checks and commit: `feat: check documents in the background`.

---

### Task 4: Deletion

Branch `feature/delete-documents`. First request, item 2, and the extra points of the second.

**Files:** `review/deletion.py`, `review/state.py`, `review/stores.py`, `review/aws_stores.py`, `storage.py`, `run_logging.py`, `llm_client.py`, `checker.py`, `api.py`, `api_errors.py`, `.gitignore`. Page: `api/client.ts`, `pages/DownloadPage.tsx`, `components/DeleteNow.tsx`, `pages/UploadPage.tsx`, `lib/help.ts`. Tests: `test_deletion.py`, `test_tracing.py`, `DownloadPage.test.tsx`.

**One way to delete.** "Delete now", the 24 hours and a refused document all use `delete_document`. Its steps:

1. **Mark the run**, in one transaction: `has_text` becomes false, a running check becomes `failed`, and the record in `TO-DELETE` becomes due now. **From here the app refuses the document**, whatever happens next.
2. Delete the text records and the working copy of a check.
3. Delete the file.
4. Only when 2 and 3 have both worked, remove the record in `TO-DELETE`.

| What fails | What happens |
|---|---|
| Step 1 | Nothing is deleted, so the two stores cannot disagree. The user sees an error and the button stays |
| Step 2: DynamoDB fails, also when S3 works | The document is refused. Step 3 is still tried. The record in `TO-DELETE` stays |
| Step 3: S3 fails after DynamoDB worked | The same |
| The server stops between two steps | The same, because the list is in the database and not in memory |

The app works through what is due when it starts and then every 10 minutes, until both stores have deleted. All steps can be repeated safely. S3's one-day rule and DynamoDB's expiry stay as a safety net for when the app is switched off.

**Produces:**

```python
TEXT_KEPT, RUN_KEPT = timedelta(hours=24), timedelta(days=30)             # review/state.py, and the state "gone"

def delete_document(run_id: str, runs: RunStore, originals: OriginalStore, working: Path, now: datetime) -> bool: ...
    # review/deletion.py. False: refused, but something is left to delete
def delete_due(settings: Settings, now: datetime) -> None: ...            # one failure does not stop the others

# RunStore gains; start also adds the record in TO-DELETE, due 24 hours after upload:
def mark_deleted(self, run_id: str, now: datetime) -> None: ...
def delete_text(self, run_id: str) -> None: ...
def due(self, now: datetime) -> list[str]: ...
def deletion_done(self, run_id: str) -> None: ...
def forget_old(self, now: datetime) -> None: ...   # SQLite: rows after 30 days. DynamoDB expires them itself
```

- `DELETE /runs/{id}` gives 200 `{"state": "gone"}`, or 202 `{"state": "deleting"}` when something is left. After either, and always after 24 hours, every address that shows text gives **410** "This document has been deleted."
- After that `GET /runs/{id}/history` still gives the decisions, without typed text. After 30 days the run gives 404.
- `restart`, `finish` and `add` save nothing once a run is marked.

- [x] **Step 1: Write the failing tests**, on both versions unless marked:

```python
SECRETS = ("made-up.docx", "Confidential Zebra", "the Supplier")  # name, quote, typed text

@pytest.mark.parametrize("how", ["delete now", "after 24 hours"])
def test_delete_leaves_no_text(api, how):
    # upload, accept, type a replacement, then delete, or move the clock and run delete_due
    for secret in SECRETS:
        assert secret not in everything_stored(api)
        # local: raw bytes of the database, uploads/, checking/ and logs/. aws: bucket and table, with gzip undone
    assert statuses(api) == {410}  # review, preview, decisions, result, corrected, report, check again
    assert [e["action"] for e in api.history()] == ["accept", "replace"]  # the decisions stay

@pytest.mark.parametrize("broken", ["text", "file", "to-do record"])
def test_a_half_failed_delete(api, broken):
    # that one step fails once
    assert api.http.delete(api.run).json() == {"state": "deleting"}
    assert statuses(api) == {410}
    delete_due(api.settings, later)
    assert no_secret_is_stored(api) and runs.due(later) == []

def test_when_marking_fails_nothing_is_deleted(api): ...   # an error, the document opens, a second try works
def test_a_failed_delete_survives_a_restart(api): ...      # new store objects finish it

@pytest.mark.parametrize("age, status", [("23:59:59", 200), ("24:00:01", 410)])
def test_the_app_refuses_what_is_older_than_a_day(api, age, status): ...  # the text is still stored

def test_after_30_days_the_run_is_unknown(api): ...        # 404, although the records are still stored

def test_delete_during_a_check(api):
    # the fake AI deletes the document during its first request
    assert backend.requests_sent == 1                      # no more text goes to the AI
    assert no_secret_is_stored(api) and statuses(api) == {410}

def test_a_decision_after_a_delete_saves_nothing(runs): ... # deleted between reading and saving
def test_delete_twice(api): ...                            # 200 both times
def test_the_logs_never_have_text(api, caplog, capsys): ... # also when S3, DynamoDB or the check fails
def test_the_trace_has_no_file_name(): ...

def test_first_start_with_old_documents(local, capsys):
    # two runs of 25 hours, one of 1 hour, and one old file without a run
    first_start(); assert capsys.readouterr().out.count("3 documents are older than 24 hours") == 1
    first_start(); assert capsys.readouterr().out == ""    # only once
    # the young one is still there, and old lines of runs.jsonl have no file name
```

- [x] **Step 2:** Run them, see them fail, then build it.
  - `ReviewService` refuses in one place, before it reads any text. Its clock is `now`, which it already has.
  - SQLite empties the text columns and uses `PRAGMA secure_delete = ON`, so the old text does not stay in the file.
  - `LLMClient` gets `wanted: Callable[[], bool]` and asks it before each request. `run_check` passes a function that looks whether the run is still being checked.
  - At the start, working copies left by a crash are removed.
  - The run log leaves out the file name and the error text. Online it goes to standard output, not to a file. The file name also goes out of the Langfuse trace, because we could not delete it there.
- [x] **Step 3: The first deletion on a laptop.** At each start, every run with text that has no record in `to_delete` gets one, and so does a file in `uploads/` without a run. (Planned: only when the table is made. But an older branch that runs in between does not write the list.) Before anything is deleted, the app prints once: "3 documents are older than 24 hours and will be deleted now." It prints the number only, no names, and nothing when there are none. Old lines in `logs/runs.jsonl` lose their file names in the same step.
- [x] **Step 4: Write the failing page tests, then build the footer of the Download page** with the words of the approved screen. "Delete now" asks "Delete the document and all its results? You will not be able to undo fixes or download it again." with **Yes, delete it** and **Keep it**. Then it says "Deleted. Your document and any text taken from it are gone from this app." with a link **Check another document**, and the document disappears from the page. For `deleting` it says "Nobody can open this document any more. A part of it could not be deleted yet, and the app keeps trying." Escape cancels. An error is shown and the button stays.
- [x] **Step 5:** The Upload page gets the text of the approved screen instead of "Use made-up documents only for now…". The known limit "Documents are kept" becomes "Documents are kept for a day": "After 24 hours nobody can open a document here, and it is deleted with its name, the quotes and your typed text. Delete now on the Download page does this at once. Text for the AI checks goes to the AI provider, which may keep it for a limited time." Its reason says that the app deletes within about 10 minutes after the 24 hours while it runs, and that AWS's own deletion can take days when the app is off.
- [x] **Step 6:** Run all checks and commit: `feat: delete documents after a day or at once`.

---

### Task 5: The access code

Branch `feature/access-code`. First request, item 4, with answers 3 and 4 of the second.

**Files:** `access.py`, `api_access.py`, `api.py`, `config.py`, `README.md`. Page: `api/client.ts`, `App.tsx`, `pages/UploadPage.tsx`, `pages/DownloadPage.tsx`, `components/AccessForm.tsx`, `components/TourButton.tsx`, `lib/useAccessCode.ts`, `lib/help.ts`, `vite.config.ts`. Tests: `test_access.py`, `Access.test.tsx`. Docs: `docs/decisions/0010-access-code-and-cookie.md`.

**The cookie.** The page sends the code once, to `POST /access`. The server compares it and sets a cookie, which the browser then sends with every request, also for the download link.

- It holds the time it ends, 12 hours later, and a signature of that time. The server checks both, so nobody can make it last longer.
- The signing key is worked out from the access code with `hashlib.scrypt`, once at the start. So a restart or a release does not ask again, and a new code signs everyone out.
- It is `HttpOnly`, so scripts on the page cannot read it, and `SameSite=Strict`. Online it is also `Secure`, so it is sent only over HTTPS.

**The limit.** Ten wrong tries in 10 minutes from one visitor stop that visitor for the rest of the 10 minutes. Others notice nothing.

- **A cookie with a wrong signature counts as one wrong try.** The key comes from the code, so someone could otherwise guess codes by sending made-up cookies. A browser sends its cookie with every request, so the same wrong cookie counts only once per visitor, however often it comes. This is what every browser has after the code was changed.
- **An expired cookie with a correct signature never counts.** It proves that the visitor had the right code.
- In both cases the 401 answer also tells the browser to delete the cookie, with the same name, path and settings that it was set with.
- A stopped visitor is also refused with the right code or a new right cookie, or guessing could go on. A cookie that this server has already accepted keeps working, so one person's mistakes do not throw out colleagues who share an address.
- **Online the visitor is the address in `CloudFront-Viewer-Address`**, without the port. The app never reads `X-Forwarded-For`, to which a visitor can add. If the header is missing, there twice or not an address, the request is refused and the log says that the setting is wrong. The app does not fall back to another address.
- **On a laptop it is the direct address of the connection.** The commands in `README.md` get `--no-proxy-headers`.
- For IPv6 the first 64 bits count, because one visitor usually has all addresses behind them.

**Produces:**
- `Settings.access_code: SecretStr | None`, from `DOCQA_ACCESS_CODE` only, never from `config.yaml`. Empty means off on a laptop. **Online the app refuses to start without a code or with one shorter than 16 characters**
- `class Access(code: str | None, now: Callable[[], float] = time.time)` with `enter(visitor: str, code: str) -> str | None`, which gives the cookie, and `allows(visitor: str, cookie: str | None) -> bool`. Both raise `TooManyTries`
- `visitor_of(scope: Scope, online: bool) -> str`
- `GET /access` gives `{"needed": bool}`: is a code still needed from this browser? `POST /access` takes `{"code"}` and gives 200, 401 "This access code is not right." or 429 "Too many wrong codes. Try again in 10 minutes."
- Without the cookie, everything else gives 401 "Enter the access code first." Open are only `/health`, `/access` and the files of the page: `/`, `/index.html`, `/favicon.svg`, `/assets/...`. **A new address is closed unless someone opens it**

- [x] **Step 1: Write the failing tests**

```python
def test_every_address_needs_the_code(http):
    for route in app.routes:  # taken from the app, so a new route is covered too
        if route.path not in OPEN:
            assert call(http, route).status_code == 401, route.path
    # includes /docs, /openapi.json, /help and /sample

def test_the_code_opens_everything(http): ...              # POST /access, then /help and the download link

def test_one_visitor_cannot_lock_out_another(online):
    assert [enter(online, "192.0.2.1", f"wrong {n}") for n in range(11)] == [401] * 10 + [429]
    assert enter(online, "192.0.2.1", CODE) == 429
    assert enter(online, "192.0.2.2", CODE) == 200
    clock.forward(minutes=10)
    assert enter(online, "192.0.2.1", CODE) == 200

def test_made_up_cookies_count_as_wrong_codes(online): ... # ten different ones, then 429, also with the right code
def test_an_expired_cookie_never_counts(online):
    # nine wrong codes, then 20 different expired cookies with a correct signature, 50 requests each
    assert statuses == {401} and enter(online, VISITOR, CODE) == 200

def test_a_cookie_with_a_wrong_signature_counts_once(online):
    # after the code was changed: the old cookie 50 times, then nine wrong codes: 401 each time
    assert enter(online, VISITOR, NEW_CODE) == 429         # one cookie and nine codes make ten
    # and with eight wrong codes instead of nine, the new code gives 200

@pytest.mark.parametrize("cookie", ["expired", "wrong signature", "nonsense"])
def test_the_browser_is_told_to_delete_a_bad_cookie(online, cookie): ...
    # 401 with Set-Cookie: empty, Max-Age=0, Path=/, and Secure online. The next request has no cookie
def test_no_cookie_is_not_a_wrong_try(online): ...         # 50 requests without one, then the code works
def test_a_colleague_who_is_in_stays_in(online): ...       # same address, cookie accepted before the stop

def test_x_forwarded_for_changes_nothing(online, laptop): ... # a new value for each try, and still 429
@pytest.mark.parametrize("header", [[], ["nonsense"], ["192.0.2.1:1", "192.0.2.9:1"]])
def test_without_a_clear_address_nobody_gets_in(online, header): ...
@pytest.mark.parametrize("header, visitor", [
    ("198.51.100.10:46532", "198.51.100.10"), ("2001:db8:1:2:3:4:5:6:46532", "2001:db8:1:2::/64")])
def test_visitor_address(header, visitor): ...

def test_a_restart_does_not_ask_again(): ...               # a new Access with the same code allows the cookie
def test_a_new_code_signs_everyone_out(): ...
def test_the_cookie_ends_after_12_hours(): ...             # 11:59:59 yes, 12:00:01 no, and a changed time no
def test_the_cookie(online, laptop): ...                   # HttpOnly, SameSite=Strict, Max-Age 43200. Secure online only
def test_the_code_is_in_no_log_answer_or_setting(http, caplog): ...  # also not in repr(settings)
def test_off_by_default(laptop): ...                       # needed is false and every address answers
@pytest.mark.parametrize("code, starts", [("", False), ("x" * 15, False), ("x" * 16, True)])
def test_online_needs_a_proper_code(code, starts): ...
```

- [x] **Step 2:** Run them, see them fail, then build it as a small ASGI class. Compare with `hmac.compare_digest`, and check the signature before the time, because only a correct signature makes an expired cookie harmless. Wrong tries are kept in memory as hashes and dropped after 10 minutes.
- [x] **Step 3: Write the failing page tests.**
  - When a code is needed, the Upload page shows **Access code** above **Your name**, as a password field with the hint "The code you were given". When it is not needed, the field is not there.
  - "Check document" and "Take the tour" both send the code first. A wrong one shows the server's message at the field, and nothing is uploaded.
  - Any other page that gets a 401, Help included, shows `AccessForm` at the same address. After the right code the page opens. This also covers the end of the 12 hours.
  - The code is in no address, in neither browser storage, and not in the field after it was accepted.
- [x] **Step 4:** Build it. `client.ts` reports a 401 in one place and `App.tsx` listens. Add `/access` to the Vite proxy, and to `apiAnswers` as "not needed", so the other tests stay as they are.
- [x] **Step 5:** New text for the known limit "There is no sign-in": "There is one shared access code and no accounts. A name is whatever someone types, and anyone with the code and the link can open the document." Write decision 0010, with its limits: one cookie cannot be cancelled without changing the code, and each container counts wrong tries for itself and forgets them when it stops. Update "Do not put this app online yet" in `README.md`: what is still missing is in the list below. Run all checks and commit: `feat: ask for a shared access code`.

---

## Review focus

What is most likely to go wrong for a user, and the test that covers it:

1. A release or a short network failure while the page waits: it keeps asking (Task 3, step 3).
2. "Delete now" while a check runs, or while someone else decides: nothing comes back (Task 4, step 1).
3. A document with so many findings that they do not fit in one record (Task 2, step 2).
4. The cookie ends while a page is open: the page asks for the code and stays where it was (Task 5, step 3).
5. Two people press "Check again" together: one check runs (Task 3, step 1).

## What differs from the approved architecture

| Approved | This plan | Why |
|---|---|---|
| Quotes in DynamoDB, not said how | Compressed pieces, not one record per finding | Thousands of findings would mean thousands of writes and a half-saved result after a crash |
| AWS deletes by itself, up to days late | The app deletes too, about 10 minutes after the 24 hours. AWS's own deletion is the safety net | The app must finish a half-failed delete anyway, and the same list does both |
| The run list gets a DynamoDB version | The list is removed | Owner's decision. A document opens only with its address |
| Every request checks the access code | The code is checked once, then a signed cookie | The download is a plain link and cannot send a code |
| Nothing about a limit on wrong codes | Ten in 10 minutes for each visitor, by CloudFront's header | Owner's decision |
| Not mentioned | `/access` is open too, besides `/health`, and so are the page's own files | Otherwise nobody could type the code |
| A refused document is saved, then deleted | A wrong type, size or format is refused before anything is saved | Simpler, and the message stays on the form |
| The access code beside the name on a wide screen (the approved screen) | Above the name on every screen | The owner's request says above |
| The page asks every two seconds on the Upload page | It goes to the review address first and asks there | The user has the link at once, and can close the page |

**For the hosting plan, not built here.** The app must not go online before these:

- **Built since then:** the app refuses to start online without the API key or with wrong settings, `/health` shows the version, there are limits on the unpacked size of a file and on the checks at once and per day, and there is a Dockerfile.
- **CloudFront must add `CloudFront-Viewer-Address` with an origin request policy**, pass cookies on and cache no API answer. AWS's documentation says that the header contains the visitor's address. It does not say in so many words that a header sent by the visitor is replaced. **Test this on AWS before anyone gets the address:** send a made-up one and see that it changes nothing.
- Terraform must match this code: the table keys, `expires_at` as the expiry field, the one-day S3 rule without versioning, no DynamoDB backups (they would keep deleted text), logs kept for 30 days, and `stopTimeout = 120`. Uvicorn is the main process of the container and runs with `--no-proxy-headers`.
- The application role needs `s3:ListBucket` besides reading, writing and deleting files. Without it, S3 answers "access denied" instead of "not found" for a missing file. It needs no `Scan` on the table.
- **Set `AWS_DEFAULT_REGION` in the task definition.** boto3 does not read `AWS_REGION`, which ECS sets by itself.

**What the app cannot delete:** the AI provider's own copy of the text, which the Upload page mentions, and a corrected file that someone has downloaded.

`moto` is a stand-in. Whether S3 and DynamoDB behave the same is only known after a test on AWS.

## Decided by the owner

27 December 2026:

1. The approved architecture and the owner's requests are the spec.
2. `GET /runs`, the list of all runs, is removed.
3. Wrong codes are limited per visitor, by the address that CloudFront sets. On a laptop by the direct address. Online the code has at least 16 characters.
4. The cookie's key comes from the access code, so a restart does not ask again and a new code signs everyone out. It lasts 12 hours, scripts cannot read it, and online it is sent only over HTTPS. An expired cookie never counts as a wrong try. One with a wrong signature counts once, and the server tells the browser to delete it.
5. The first start after Task 4 may delete the old local documents. It first prints once how many.

## Problems we hit

- **The page tests sometimes failed on a busy computer** (27 December 2026). Two causes:
  - The longest tour tests take 2 seconds, and more than the limit of 5 on a busy computer. On one shared processor core, two of them stopped at 5 seconds, although nothing was wrong. A test now has 30 seconds, `findBy` and `waitFor` look for 5 seconds instead of 1, and two test files run at once instead of three.
  - "the spotlight glides to the next part" was really unsteady. It counted how many outlines were drawn in half a second, and a busy computer draws fewer. Its clock now moves with each frame, and it also passes when a frame takes 150 ms.
- **AWS's own library logs whole requests at level DEBUG,** so also typed text and file names (Task 2). `test_logs_hold_no_document_or_typed_text` found it. `aws_client` now keeps that library at INFO, whatever the level of the app.
- **SQLite has no column for the choices of a run that is being checked** (Task 2). Until the result is there, the column `data` holds only the choices.
- **If a check stops with an unexpected error, its file and its run now stay** (Task 2), because `/check` saves both first. The run says "This document is still being checked." until Task 3 marks it as failed.
- **A refused file is saved and deleted again** (Task 2). From Task 3 on, a wrong type, size or format is refused before anything is saved.
- **`moto` does not look at the size of a transaction** (Task 2). AWS refuses more than 4 MB, and then a run would have stayed "still being checked". `finish` now adds up the size itself and refuses the document above 3.5 MB or 100 records, with a message to split it. Task 3 must show this message as `refused`.
- **S3 can save a file while its answer is lost** (Task 2). boto3 then tries again, and S3 says that the file is already there. `save` now compares the bytes, and the same bytes are a success.
- **A server that is stopping refuses new requests while it finishes a check** (Task 3, tried). At first five failed requests in a row ended the waiting, which is only about 10 seconds. Now the page tries for a minute, and **Try again** goes on.
- **A crash leaves a working copy of the document in `checking/`** (Task 3, seen after SIGKILL). Checking again does not remove it. Task 4 removes such copies when the app starts.
- **Two checks of one document could have had the same start time** (Task 3), because the times had whole seconds. Then a late result could count for the wrong check. "Check again" now saves its time with microseconds.
- **"Check again" without a stored file gives 404** (Task 3). It happens only when the server stops between saving the run and saving the file, and then only a new upload helps.
- **ruff found two wrong import orders on a fresh copy, but not here** (Task 3). Without a setting, ruff looks whether an imported file exists to decide if a package is ours. The tests were sorted before `checker.py` and `state.py` existed, and the cache kept that result. `known-first-party` now says it, and the checks use `--no-cache`.
- **`secure_delete` is not enough for an older database** (Task 4). It overwrites only what is deleted while it is on. Text that an earlier version left in unused parts of the file stays. So each deletion also runs `VACUUM`, which writes the whole file again. That is quick for a small database.
- **A write-ahead log would keep the text too** (Task 4). The app does not use one, but another program can switch it on. The deletion then empties it, and tries again later if another program is using it.
- **Reasons why a check did not run could quote the document** (Task 4). The first version saved the words of an unexpected error, also in `logs/runs.jsonl`. The deletion and the first start cut them off, and the kind of error stays.
- **An unexpected error was printed with all its words** (Task 4). A handler for `Exception` answers the user, but Starlette raises the error again and uvicorn prints it. `UnexpectedErrors` in `api_errors.py` now catches it first and logs the type and the place in the code.
- **DynamoDB deletes the records of one run one by one** (Task 4). With a part of the text gone, a run could not be opened and gave an error. The run now knows how many pieces of text it had, and a missing one counts as deleted.
- **A name can hide in the file's ending** (Task 4), as in "Only .docx files are accepted, not '.Smith contract'." The user still reads that. The log and the trace leave the ending out.
- **An upload was looked at in the computer's temporary folder** (Task 4), and a crash could leave it there. It is now looked at among the working copies, which each start removes.
- **A stopped visitor could have gone on guessing with cookies** (Task 5): sign an old time with each guessed code and see whether the answer says "expired". A stopped visitor now gets the same answer for every cookie.
- **A code in `.env` would have been ignored** (Task 5), because only the API key was read from there, and the app would have been open without a word. The code is now read from the environment first, then from `.env`. In `config.yaml` it stops the start.
- **The page did not notice when the 12 hours had ended at a download** (Task 5), because the browser follows that link by itself. A click now also asks whether the code is needed.
