# Backend audit

Date: 2026-12-26
Status: Report only. No code was changed. Work starts after a spec is approved.

## What was audited

Commit `6697d63` on `feature/import-backend` (pull request #3, still open). `develop` and this branch have no backend code yet, so **merge #3 before starting any fix**. File references below are to that commit, inside `backend/`.

**Overall:** a sound base. The checks, guardrails and tests are clear and mostly well separated. One bug hides real findings and should be fixed first. Most of the rest is small, or depends on the hosting, which has since been approved.

| Check | Result |
|---|---|
| `ruff check .` | Passed |
| `pytest -q` | 96 passed (Python 3.14, fake LLM) |

Grades follow `AGENTS.md` section 5. **Tested** means the problem was reproduced with a small script. **Read** means it was found by reading the code.

## Findings

### Critical

**1. Real rule findings are thrown away.** Tested.
The evidence check exists to catch text the AI made up, but it also runs on the exact rules. It blocks correct findings when the quote is built differently from the paragraph text. The report then says `final` with nothing found. Three cases:

- wrong font in text containing a tab (`parser.py:71` drops tabs and line breaks, `run.text` keeps them)
- two separate highlights in one paragraph, joined into one quote (`leftover_markup.py:29`)
- a comment on an empty paragraph, quoted as `(comment)` (`leftover_markup.py:26`)

*Fix:* run the evidence check on AI findings only (`workflow.py:88`), keep tabs and line breaks as spaces in the paragraph text, and report each highlight separately.

### Medium

**2. AI checks fail on documents over 420 paragraphs.** Tested with a fake model reading one block per turn.
At 420 paragraphs all three checks finish. At 421 all three fail, after 24 paid calls. The accepted limit is 2,000 (`config.yaml`), and the evaluation documents have only about 20.
*Fix:* lower `max_paragraphs` to 400. Raise it only after testing real long documents.

**3. Parsing is slow, and the limit is checked too late.** Tested.
500 one-run paragraphs take 1.4 seconds, and 500 with four runs each take 3.1. About 90% of the profiled time is python-docx looking up the same style repeatedly (`parser.py:39`, `68`). The paragraph limit is applied only after parsing, so a 37 KB file with 10,000 paragraphs ran for 55 seconds before being refused (other tests were running at the same time).
*Fix:* look up each style once, and check the unpacked size and paragraph count before parsing.

**4. Some content is skipped without saying so.** Tested.
The report looks clean when these are present:

- placeholders in tables and headers (footers and footnotes are not read either)
- fonts that come from the document defaults or theme: the font reads as unknown and the rule skips it
- tracked moves
- automatic heading numbers: neither the numbering rule nor the AI sees them, so correct cross-references may be reported as broken (that last effect was not tested)

*Fix for now:* state in the report what is not checked. Tables are the most useful one to add later.

**5. An incomplete report is still called `final`.** Tested.
If the AI checks fail or the key is missing, the status is `final` and only the `partial` flag shows the gap. A test expects this, so it looks deliberate, but it is easy to miss in a new front end.
*Fix:* make the React page show `partial` clearly, or add a separate status (question 2).

**6. Errors leave no trace.** Read.
`pipeline.py:23` turns every parser error, including our own bugs, into "could not be read" and drops the cause. The backend has no application logging.
*Fix:* log the exception type and run ID, never document text.

**7. The API does not describe its responses.** Tested.
`/check` has an empty schema, and the run and queue endpoints return plain dictionaries, so React types would be guesses. `AGENTS.md` asks for typed models.
*Fix:* add response models for a run and a finding.

**8. Headings and file names reach the AI unprotected.** Tested that they are not escaped; the effect on the model was not tested.
Paragraph text is escaped and marked as data. The outline sent first is not (`skills/llm/base.py:70`), nor are style names (line 65). A heading can therefore contain fake instructions.
*Fix:* escape them in the same way.

**9. One function checks, logs and saves.** Read. **Depends on hosting** for timing.
`check_and_log` (`run_logging.py:86`) mixes logic and storage, against `AGENTS.md` section 6.
*Fix:* split it together with the move to S3 and DynamoDB, so it is changed once.

### Low

| # | Finding | Evidence |
|---|---|---|
| 10 | An upload named `..` or with a very long name gives a 500 error (`api.py:114`). Save under a fixed name | Tested |
| 11 | A rejected upload shows the server's temporary path as the document name (`workflow.py:163`) | Tested |
| 12 | `/runs?limit=-1` returns every run | Tested |
| 13 | An AI reply cut off at the token limit is treated as a badly formed one and retried with the same limit; `stop_reason` is never read | Read |
| 14 | A run and its findings are saved in two steps, so a crash between them leaves a run with no findings. **Depends on hosting** | Read |
| 15 | `pyproject.toml` lists no dependencies, and `requirements.txt` mixes runtime, test and Streamlit packages | Read |
| 16 | No type checker is set up, although `AGENTS.md` section 6 asks for one | Read |

## Depends on hosting (approved on 26 December 2026)

Most of these are already listed in [the architecture comparison](../architecture/comparison.md#code-changes-every-option-needs). The hosting is now [standard ECS on Fargate](../decisions/0005-host-on-ecs-fargate.md), but this work still needs its own approved spec. Grades assume the app is reachable from the internet.

| Finding | Grade if hosted | Applies to |
|---|---|---|
| No sign-in: anyone can read every run and spend API credit | Critical | All options |
| SQLite and the log file are lost when the container or function is replaced | Critical | Lambda and ECS. EC2 can keep SQLite |
| A missing API key looks healthy: `/health` says `ok` | Medium | All options |
| No total time limit, and `/check` waits for the whole check | Medium | All options; most urgent on Lambda |
| No limit on checks running at once | Medium | All options |
| Settings and prompts are found relative to the source folder | Medium | Any image that installs the package normally |

## Over-engineering

| Part | Advice |
|---|---|
| `scripts/build_showcase.py` | Delete. It builds the original project's web pages |
| `rejected_findings`, `apply_review`, `get_run` | Delete. Nothing uses them except tests |
| Langfuse tracing (`tracing.py`, its tests and package) | Suggest removing. It is off by default and the run log already records cost, time and errors (question 3) |
| Every run saved to both SQLite and a JSON file | Keep one. **Depends on hosting** |
| Streamlit app, `display.py`, replay mode and their tests | Delete when React replaces them. The API does not use them. *Since 27 December 2026 the API uses `ReplayClient` for the tour's sample and `display.py` for the "Not checked" sentences, so both stay* |
| LangGraph | More than this flow needs: one split and one join. Keep it, because `AGENTS.md` names it, but do not build more on it |
| Three near-identical AI check files | Leave. Merging them saves little |

Keep the old prompt versions, the evaluation and the fake LLM. They earn their place.

## Plan

One pull request each, with a test for every behaviour.

- [ ] 1. **Stop losing findings** (1). Add the three failing cases as tests first, then run the free rules-only evaluation to confirm the scores have not moved.
- [ ] 2. **Safe input** (2, 3, 8, 10, 11). Lower the limit, check size before parsing, look up styles once, escape headings, use a fixed file name.
- [ ] 3. **Ready for React** (4, 5, 6, 7, 12). Response models, clear `partial` and "not checked" information, basic error logging.
- [ ] 4. **Remove unused code.** The first two rows above, and Langfuse if agreed.
- [ ] 5. **Hosting work** (9, 14, 15 and the hosting table). Hosting is approved. Needs its own spec.

Findings 13 and 16 can stay as notes.

## Questions for the owner

1. Must tables be checked in the first release, or is a "not checked" note enough?
2. Should an incomplete check have its own status, or stay `final` with a warning?
3. Can Langfuse be removed?

## Not checked

- The real Anthropic API. No paid calls were made.
- Real Word documents. The tests used generated files only.
- Python 3.11 to 3.13, although the project says 3.11 or newer.
- Known vulnerabilities in the packages.
- The quality of the Streamlit code, because it is being replaced.

Outside `backend/`: the root `README.md` still says the application code is not copied in. Correct it in pull request #3.
