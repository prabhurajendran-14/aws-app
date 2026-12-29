# AI Document QA Workflow on AWS

A proof of concept based on the [AI Document QA Workflow](https://github.com/prabhurajendran-14/ai-document-qa-workflow). It runs as a web application on AWS, and has been live since December 2026. This repository holds the backend, the web page, and the code that puts them on AWS.

> **It is a proof of concept, so use only made-up documents.** A visitor needs an access code. The address and the code are not in this repository. Please ask the owner for them.
>
> **It deletes documents.** 24 hours after its upload, a document is deleted with its name, the quotes and the typed text. The first start after an update from an older version also deletes the older documents in `backend/uploads`. Save any corrected copy you still need before you start it.

## Architecture

[![GitHub Actions and Terraform release one container on ECS Fargate. Visitors reach it through CloudFront and a private load balancer. It uses S3, DynamoDB, Parameter Store, CloudWatch and the Anthropic API](docs/architecture/diagrams/02-ecs-fargate.png)](docs/architecture/02-ecs-fargate.md)

How it works, and why it was chosen: [ECS Fargate](docs/architecture/02-ecs-fargate.md) and the [comparison with two other options](docs/architecture/comparison.md).

## Purpose

Checking a Word document by hand before it goes out is slow, and small problems are easy to miss. This application checks fonts, headings, numbering, leftover markup, placeholders, defined terms, cross-references and party names, then shows a report. Uncertain findings go to a person to accept or reject.

Those checks were built and evaluated in the original project. This repository adds two more, for non-breaking spaces and for spacing. The user picks a document type and a font before each check, on the web page or through the API.

## Status

| Area | State |
|---|---|
| Backend: checks and API | In `backend/`. Live on AWS, and runs on a laptop |
| Document type and font choices | Done, in the API and the web page |
| Non-breaking space and spacing checks | Done, in the API and the web page |
| Applying fixes, Replace wording, undo and the corrected `.docx` | Done, in the API and the web page |
| Font and size as a fix | Done, in the API and the web page |
| GitHub to AWS sign-in (OIDC) | Done, tested |
| Architecture | ECS Fargate behind CloudFront. Live |
| Storage in S3 and DynamoDB | Live |
| Deleting documents after 24 hours, or at once with Delete document | Live. Delete document was tried on AWS. The deletion after 24 hours is covered by the automatic tests only |
| One shared access code | Live, and tried on AWS. Off on a laptop unless it is set |
| Safeguards for the app online: what it needs to start, and limits on checks and on the unpacked size | Live. The limits are covered by the automatic tests only |
| React web page: upload, review check by check, preview with the original, change report, Help and a guided tour with chapters | In `frontend/`. Live on AWS, and runs on a laptop |
| Docker images | One image for the page and the API. It runs on AWS and on a laptop |
| Terraform | In `infra/`. Applied |
| Pull request and deploy pipelines | In `.github/workflows/`. A pull request runs `verify`, `test` and `build`. A merge into `develop` also runs `deploy` and `verify_deploy`, which release the app ([jobs](docs/deployment/README.md#the-pipelines)) |

Update this table in the pull request that changes it.

### What was tested on AWS

The owner did these tests on 28 December 2026. All of them passed. They were done with the version before the new page design. The automatic tests need no AWS: on the same day, 1,764 for the backend and 476 for the web page passed.

| Test | Result |
|---|---|
| The whole journey with a short made-up document | Upload, review, download and change report work, with all three AI checks |
| How long a check takes | 20 paragraphs: 6.0 seconds. 400 paragraphs: 16.8 seconds. Each number is from one check |
| A document of 1,950 paragraphs, close to the limit of 2,000 | With the font Calibri 11, it can be checked, reviewed and downloaded, and Word opens the copy. It is too long for the AI checks, so only the rules ran |
| Wrong access codes, with a made-up visitor address in each request | After ten wrong codes the app answers 429, so the made-up addresses did not help |
| Delete document | The file and the text records were gone from S3 and DynamoDB |
| Going around CloudFront | The load balancer is internal, and three direct requests got no answer |
| A release during a check | A check of 400 paragraphs, started while a new version (#26) was being released, finished normally. `/health` kept answering |
| A release that is broken on purpose | AWS went back to the old version by itself. `/health` was asked 206 times in 17 minutes, and every answer was good |
| Memory | The container used at most 25% of its 1 GB on that day, also in the hour when it checked the document of 1,950 paragraphs |

## How a check works

`backend/src/docqa/workflow.py` puts the steps in order with LangGraph. The boxes have the names from the code.

```mermaid
flowchart TD
    begin([Uploaded document]) --> parse["<b>parse</b><br/>checks the limits and reads the file"]
    parse -- cannot be checked --> refused([Refused, with a message])
    parse --> rules["<b>rules</b><br/>exact checks in plain Python"]
    parse --> llm["<b>llm_skills</b><br/>three checks with the AI"]
    rules --> guardrails["<b>guardrails</b><br/>removes AI findings that do not quote the document"]
    llm --> guardrails
    guardrails --> route["<b>route</b><br/>sorts the findings by how sure the AI was"]
    route --> report["<b>report</b><br/>puts the result together"]
    report --> finish([A person decides on the findings])
```

`rules` and `llm_skills` run at the same time, and `guardrails` waits for both. The three AI checks are defined terms, cross-references and party names.

The box `guardrails` is one of several protections:

| Protection | What it does |
|---|---|
| Limits for the file | Only a real `.docx`, with at most 10 MB, 50 MB unpacked and 2,000 paragraphs |
| Document text is data | The AI gets paragraphs between fixed marks, and the text cannot fake these marks. The prompts say that instructions inside the document must not be followed. Headings and the file name do not have the marks yet ([known limits](docs/known-limits.md)) |
| Fixed form of the answer | The AI must answer in a fixed form, which the app checks. After a wrong answer it asks again, at most twice |
| Evidence check | An AI finding stays only if its quote is really in the paragraph that it names. Quote marks and spaces may differ, words may not |
| Sorting | The AI says how sure it is, from 0 to 1. Below 0.2 the finding is dropped. From 0.2 up to 0.7 it goes to a person as not sure. Findings of the rules always count as 1 |
| Limits for time and cost | At most 30 AI requests and 5 minutes for a document. No AI checks above 420 paragraphs |
| When the AI fails | The app tries again up to 3 times after a timeout, a rate limit or a server error. If that does not help, the result of the rules still appears, and says which checks did not run |

The numbers are in `backend/config.yaml`.

## How good are the checks

The original project tested the checks on 21 December 2026, with 10 made-up documents that were not used while building them: 3 without errors, 6 with errors, and 1 with a false instruction to the AI. Together they have 14 planted errors.

| | Run A: rules only | Run E: rules and AI, with the model and prompts of today |
|---|---|---|
| Planted errors found (recall) | 9 of 14 (64%) | 13 of 14 (93%) |
| Findings that were right (precision) | 9 of 9 (100%) | 13 of 15 (87%) |
| False alarms in the 3 documents without errors | 0 | 0 |
| Average time for a document | 0.08 seconds | 5.2 seconds |
| Average AI cost for a document | $0 | $0.0017 |

- **The two wrong findings of run E** were both marked as not sure, for a person to decide.
- **The one error it missed** is "The company" with a small c, where the document defines "the Company".
- **The false instruction** did not stop the AI from finding the real errors in that document.

**What these numbers do not show:**

- 14 errors are few. One more miss lowers recall by 7 points, and each AI check has only one or two of them.
- The documents are made up, from three templates written together with the checks. Real ones are messier, so expect lower scores.
- The AI can answer differently each time, and each run was done once.
- **The two newer checks, for non-breaking spaces and for spacing, have no score.** Only automatic tests cover them ([decision 0003](docs/decisions/0003-new-checks-stay-out-of-the-evaluation.md)).

An automatic test remakes these 10 documents, and the 30 used while building the checks, in Arial 10 and Times New Roman 12: with the saved AI answers, the 8 scored checks give the same results as in Calibri 11.

The details are in [`test_results.md`](backend/eval/results/test_results.md), and in the files of [run A](backend/eval/results/run_A_test.md) and [run E](backend/eval/results/run_E_test.md).

## What is logged

On AWS, each finished check, also one of the tour's sample, writes one line of JSON to CloudWatch, where it stays for 30 days:

| In the line | Examples |
|---|---|
| The run | Run ID, time, result, the chosen document type and font |
| The size of the document | Number of paragraphs, tables and words |
| The AI | Model, versions of the prompts, requests that had to be repeated |
| For each check and in total | Findings reported, sent to a person, dropped and blocked. AI requests, tokens, cost and time. Why a check did not run |

- **No document text is in it,** and no file name, quote or typed text. Tests check this.
- CloudWatch also gets the server's own lines: one for each request, with its path and status code. An error during a request or a check is logged without its words, because they could quote the document.
- **Langfuse is off on AWS.** The code can send the steps of a check to this service, but only with its keys, and the AWS setup has none.
- **There is no dashboard and no alarm yet.** Somebody has to look into the log. The only message that AWS sends by itself is the budget email.

## Tech stack

| Part | Technology |
|---|---|
| Backend | Python 3.11 or newer, FastAPI, LangGraph, Pydantic |
| Web page | React, TypeScript, Vite, Tailwind, shadcn/ui |
| Word files | python-docx |
| LLM | Claude, through the Anthropic API |
| Storage | SQLite, a folder and a JSON log on the local disk. S3 and DynamoDB when chosen |
| Tests | pytest and ruff, Vitest and oxlint |
| Container | Docker, one image for the page and the API |
| Hosting | AWS: CloudFront, a load balancer, ECS Fargate, S3, DynamoDB, Parameter Store and CloudWatch |
| Infrastructure as code | Terraform |
| Pipelines | GitHub Actions |

## Repository layout

| Path | What it holds |
|---|---|
| `AGENTS.md` | Working rules for people and AI agents |
| `LICENSE` | The MIT licence |
| `backend/src/docqa/` | The checks, the workflow and the API |
| `backend/tests/` | Tests |
| `backend/prompts/` | Versioned prompts for the AI checks |
| `backend/data/`, `backend/eval/` | Made-up sample documents, the evaluation and its saved results |
| `backend/scripts/` | Command-line tools |
| `frontend/src/` | The web page: `pages/`, `components/`, `api/`, `types/` and `lib/` |
| `docs/known-limits.md` | What the app does not do yet, why, and what comes next |
| `docs/architecture/` | Hosting options and their comparison |
| `docs/decisions/` | Why we chose what we chose |
| `infra/` | The Terraform code: `bootstrap/` is applied once by the owner, `app/` by the pipeline |
| `scripts/` | Checks of an image and of a release |
| `docs/deployment/` | How to set the app up on AWS, release it and remove it |
| `docs/design/screens/` | The approved screens |
| `docs/specs/` | What each feature must do |
| `docs/plans/` | The steps to build each feature |
| `.github/` | The pipelines, the steps they share and the pull request template |

Some file names in `backend/src/docqa/` are close to each other:

| File | What it does |
|---|---|
| `checker.py` | Runs one check in the background, from the stored file to the saved result |
| `workflow.py` | Puts the steps of a check in order |
| `pipeline.py` | The steps themselves |
| `skills/` | The checks: `rules/` in plain Python, `llm/` with the AI |
| `review/` | Everything after a check: decisions, the corrected file and deleting |
| `review/stores.py` | The two interfaces for saved data, and their version for a laptop |
| `storage.py` | The SQLite database behind the laptop version |
| `review/aws_stores.py` | The version for S3 and DynamoDB |
| `models.py`, `review/models.py` | The data shapes of a check, and those of a review |

## Quick start

You need Python 3.11 or newer, [uv](https://docs.astral.sh/uv/) and, for the web page, [Node.js](https://nodejs.org/) 26, the version it was tested with. Unless it says otherwise, run everything from `backend/`.

### Install

```bash
cd backend
uv venv
source .venv/bin/activate
uv pip install -r requirements-dev.txt -e .
```

`requirements.txt` is what the app needs to run. `requirements-dev.txt` includes it and adds the test tools.

### Run it as a Docker image

You need [Docker](https://docs.docker.com/get-started/get-docker/). No AWS account and no API key is needed. Run this from the repository's root folder, the one above `backend/`:

```bash
docker build --build-arg VERSION=$(git rev-parse HEAD) -t docqa .
docker run --rm -p 127.0.0.1:8000:8000 -v docqa-data:/data docqa
```

Open <http://127.0.0.1:8000>. Stop it with Ctrl+C.

- The image keeps its database, documents and log in `/data`. `-v docqa-data:/data` keeps them in a Docker volume, so they are still there next time. Leave it out, and they are gone when the container is removed. `docker volume rm docqa-data` deletes them.
- The code in the image cannot be changed by the app, and the app does not run as root.
- To use the AI checks, set `ANTHROPIC_API_KEY` in your terminal and add `-e ANTHROPIC_API_KEY` to `docker run`. Each check then costs money. The image never holds a key, and `backend/.env` is not copied into it.

To check an image (it needs no keys and costs nothing):

```bash
scripts/check-image.sh docqa
```

It starts the image, runs the tour, checks a made-up document, and looks for a root user and for files that do not belong there.

### Run the tests

```bash
ruff check --no-cache .
pytest -q
```

The tests use a fake LLM, so they need no API key and cost nothing. For the web page, from `frontend/`:

```bash
npm ci
npm run lint
npm test
npm run build
```

### Run the web page

Build it once, from `frontend/`, with `npm ci` and `npm run build`. Then, from `backend/`:

```bash
uvicorn docqa.api:app --no-proxy-headers
```

Open <http://127.0.0.1:8000> and press "Take the tour" to see the whole app with a made-up document. FastAPI serves the page and the API. If you build the page for the first time while FastAPI is running, restart FastAPI. If the built page is not in `frontend/dist`, put its folder in `DOCQA_FRONTEND_DIR`.

To change the page and see it at once, run `npm run dev` in `frontend/` as well and open <http://localhost:5173>.

### Run the API

```bash
uvicorn docqa.api:app --no-proxy-headers --reload --reload-dir src
```

`--no-proxy-headers` matters only with an access code. Without it, uvicorn believes a visitor's address that another program on this computer writes into a request, and wrong codes could be counted for the wrong visitor.

Open <http://127.0.0.1:8000/docs> and use `POST /check` to upload a `.docx`. Two choices are required:

| Field | Values |
|---|---|
| `document_type` | `us`, or `european` for European, financial and marketing documents |
| `font` | `arial_10`, `times_new_roman_12` or `calibri_11` |

`GET /help` gives the parts of the Help page that depend on the checks: their names and descriptions, the known limits and the size limits. It is open without the access code.

`POST /sample` checks the made-up sample document of the tour instead. It takes no input, needs no access code and no API key and costs nothing, because its AI answers are saved ones ([decision 0008](docs/decisions/0008-tour-uses-saved-ai-answers.md)).

`POST /check` answers at once with a `run_id`, and the check runs in the background. A wrong file type, a file that is too large and one that is not a real `.docx` are refused in that answer. A `.docx` is a zip file, so a small one that unpacks to more than 50 MB is refused too. Ask for the status until it is `ready`, then review the document:

| Endpoint | What it does |
|---|---|
| `GET /runs/{run_id}/status` | `checking`, `ready`, `failed`, `refused` or `gone`, with a message for the last three |
| `POST /runs/{run_id}/check` | Checks the stored document again after a failed check, without an upload |
| `GET /runs/{run_id}` | The report of the check: findings, what was not checked, and whether it is complete |
| `GET /runs/{run_id}/review` | The document's text, with every finding, its place and what can be done with it |
| `POST /runs/{run_id}/preview` | The final text of a typed replacement, before it is saved |
| `POST /runs/{run_id}/decisions` | Accept, reject, replace, mark or undo one or more findings |
| `GET /runs/{run_id}/history` | Every decision, with the reviewer's name and the time |
| `GET /runs/{run_id}/result` | Ready, Draft or Blocked, the corrected text, the safety checks and what is left to do |
| `GET /runs/{run_id}/original` | The original text with its own fonts, to compare with the corrected text |
| `GET /runs/{run_id}/corrected` | The corrected `.docx`, with `(draft)` or `(corrected)` in its name |
| `DELETE /runs/{run_id}` | Deletes the document and all text taken from it. `gone`, or 202 and `deleting` when a part of it is still to be deleted. The app then tries again by itself |

- Once a document is deleted, or older than 24 hours, everything that would show its text answers 410. The history then has no typed text. After 30 days the run is unknown (404).
- To accept or undo everything, send all the finding IDs in one request.
- Positions count characters the way JavaScript does, so `text.slice(start, end)` gives the highlighted words.
- An error has a `detail` in plain words, and the `finding_ids` it is about. It never contains document text.

Without an API key, the rule checks run and the three AI checks are reported as not run. To use the AI checks, copy `.env.example` to `.env` and add your Anthropic API key. Each check then costs money.

### The access code

Without a setting, a laptop needs no code. To try it, set `DOCQA_ACCESS_CODE` in the environment or in `backend/.env`, and restart the app. It is never read from `config.yaml`, because that file is public. With `DOCQA_STORAGE=aws` the app does not start without a code of at least 16 characters.

| Endpoint | What it does |
|---|---|
| `GET /access` | `{"needed": true}` when this browser still has to send the code |
| `POST /access` | Takes `{"code": "..."}` and sets a cookie for 12 hours. 401 for a wrong code, and 429 after ten wrong ones in 10 minutes |

Without the cookie, everything except these two, `/health`, `/help`, `/sample` and the files of the page answers 401. That includes `/docs`. A new code signs everyone out. Why it works like this is in [decision 0010](docs/decisions/0010-access-code-and-cookie.md).

### The tour without the code

Anyone can take the guided tour. Without the access code, `POST /sample` also sets a **tour pass**: a signed cookie that opens that one sample document for 2 hours, and nothing else. It opens these addresses of its own run:

`GET /runs/{run_id}`, `DELETE /runs/{run_id}`, `GET .../status`, `GET .../review`, `POST .../preview`, `POST .../decisions`, `GET .../history`, `GET .../result`, `GET .../original` and `GET .../corrected`.

| Limit without the code | Setting in `backend/config.yaml` |
|---|---|
| 10 tours an hour for one visitor address | `max_tours_per_hour` |
| 200 tours a day for everyone, only online | `max_tours_per_day` |
| 120 requests a minute for one tour | `max_tour_requests_per_minute` |
| 200 decisions in one tour | `max_tour_decisions` |
| 500 characters of typed wording | `max_tour_characters` |

At a limit the answer is 429, or 422 for wording that is too long. A pass that no longer opens its document gives 401 with `"tour_over": true`. The key of the pass is made when the app starts, so a restart ends the open tours. Why it works like this is in [decision 0013](docs/decisions/0013-tour-without-the-code.md).

### What is different online

With `DOCQA_STORAGE=aws` the app counts as online. A laptop has none of these rules.

- **It does not start without what it needs:** an access code, `ANTHROPIC_API_KEY`, and a table and a bucket that it can read. The message names what is missing. It checks this before it deletes anything.
- **Only 2 checks run at once.** When both places are taken, an upload and **Check again** answer 429 with "Too many documents are being checked. Try again in a minute."
- **Only 50 checks a day,** for everyone together, from midnight to midnight UTC. After that they answer 429 too. The number is in the table, so a restart changes nothing.
- A refused upload saves nothing, and a wrong file uses up no check. The tour never counts.

The numbers are `max_checks_at_once`, `max_checks_per_day` and `max_unpacked_mb` in `backend/config.yaml`. The last one also applies on a laptop.

`GET /health` says which version runs, from `DOCQA_VERSION`. Without that variable it is `null`. It calls nothing outside the app.

### Where the data is kept

Without any setting, everything stays on this computer. These environment variables choose AWS instead:

| Variable | Value |
|---|---|
| `DOCQA_STORAGE` | `local` (the default) or `aws` |
| `DOCQA_BUCKET` | With `aws`: the S3 bucket for the files |
| `DOCQA_TABLE` | With `aws`: the DynamoDB table for runs and decisions |

On this computer, a document is in `backend/uploads/`, and its findings and decisions are in `backend/docqa.db`. For as long as it is being checked, it is also a file in `backend/checking/`.

### How long the data is kept

| What | How long |
|---|---|
| The document, its name, the quotes and the typed text | 24 hours after the upload, or until **Delete document** on the Review or the Preview page |
| Status, counts and decisions, with the reviewer's name and the time | 30 days |
| The run log, without file names or document text. In `backend/logs/runs.jsonl`, and on the standard output with `aws` | Until you delete it |

The app refuses a document from the 24th hour on. It deletes what is due when it starts and then every 10 minutes, so nothing is deleted while it is off. If a part cannot be deleted, it tries again. The command-line tools save to the same database, but only the running app deletes.

The first start after an update from an older version says how many documents are older than 24 hours, and deletes them. It also takes the file names out of the old lines in `logs/runs.jsonl`.

With `aws` and a name missing or wrong, the app does not start and says which one. Terraform makes the bucket and the table. The table's records are described in `backend/src/docqa/review/aws_stores.py`, and the reasons are in [decision 0009](docs/decisions/0009-keep-document-text-apart.md).

### Run a check from the command line

```bash
python scripts/check_one.py data/synthetic/dev/engagement_letter_19.docx --rules-only
```

This checks against Calibri 11 pt and leaves out the non-breaking space and spacing checks. To run them too, give the same two choices as on the web page, always both:

```bash
python scripts/check_one.py data/synthetic/dev/engagement_letter_19.docx --rules-only --type us --font arial_10
```

To get a corrected copy of a document with every suggested fix accepted:

```bash
python scripts/correct_one.py data/synthetic/dev/engagement_letter_19.docx corrected.docx --type us
```

It runs no AI checks, never changes the original and never overwrites a file.

## How changes are made

`develop` is the default branch, and every merge into it releases to AWS. `main` is kept for a future production version, and nothing is released from it. A pull request into either branch runs the jobs `verify`, `test` and `build`.

1. Create a branch from `develop`.
2. Write a short spec and get it approved.
3. Build it, with tests.
4. Open a pull request into `develop`.
5. Merge when the checks pass.

The full rules are in [`AGENTS.md`](AGENTS.md).
