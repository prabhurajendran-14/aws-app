# AI Document QA Workflow on AWS

A proof of concept based on the [AI Document QA Workflow](https://github.com/prabhurajendran-14/ai-document-qa-workflow). The aim is to run it as a web application on AWS. Today this repository holds the backend, the web page, and the code that puts them on AWS. Nothing is hosted yet.

> **Do not put this app online yet.** The hosting is written, but nothing was tried on AWS. What is still to do, with the tests that come before anyone gets the address, is in [the hosting plan](docs/plans/aws-hosting.md).
>
> **It deletes documents.** 24 hours after its upload, a document is deleted with its name, the quotes and the typed text. The first start after an update from an older version also deletes the older documents in `backend/uploads`. Save any corrected copy you still need before you start it.

## Purpose

Checking a Word document by hand before it goes out is slow, and small problems are easy to miss. This application checks fonts, headings, numbering, leftover markup, placeholders, defined terms, cross-references and party names, then shows a report. Uncertain findings go to a person to accept or reject.

Those checks were built and evaluated in the original project. This repository adds two more, for non-breaking spaces and for spacing. The user picks a document type and a font before each check, on the web page or through the API.

## Status

| Area | State |
|---|---|
| Backend: checks and API | In `backend/`, runs locally |
| Document type and font choices | Done, in the API and the web page |
| Non-breaking space and spacing checks | Done, in the API and the web page |
| Accepting fixes, typed replacements, undo and the corrected `.docx` | Done, in the API and the web page |
| Font and size as a fix | Done, in the API and the web page |
| GitHub to AWS sign-in (OIDC) | Done, tested |
| Architecture | Approved: ECS Fargate. Written, not on AWS yet |
| Storage in S3 and DynamoDB | The code is done and tested with a stand-in. Not tried on AWS yet |
| Deleting documents after 24 hours, or at once with Delete now | Done, for both kinds of storage. Not tried on AWS yet |
| One shared access code | Done, in the API and the web page. Off on a laptop unless it is set. Not tried on AWS yet |
| Safeguards for the app online: what it needs to start, and limits on checks and on the unpacked size | Done. Not tried on AWS yet |
| React web page: upload, review, download, change report, Help and a guided tour | In `frontend/`, runs locally |
| Docker images | One image for the page and the API. It runs on a laptop. Not tried on AWS yet |
| Terraform | In `infra/`, checked without AWS. Not applied yet |
| Pull request and deploy pipelines | In `.github/workflows/`. No release yet |

Update this table in the pull request that changes it.

## Tech stack

| Part | Technology |
|---|---|
| Backend | Python 3.11 or newer, FastAPI, LangGraph, Pydantic |
| Web page | React, TypeScript, Vite, Tailwind, shadcn/ui |
| Word files | python-docx |
| LLM | Claude, through the Anthropic API |
| Storage | SQLite, a folder and a JSON log on the local disk. S3 and DynamoDB when chosen |
| Tests | pytest and ruff, Vitest and oxlint |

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
| `.github/` | The pipelines and the pull request template |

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

`GET /help` gives the parts of the Help page that depend on the checks: their names and descriptions, the known limits and the size limits.

`POST /sample` checks the made-up sample document of the tour instead. It takes no input, needs no API key and costs nothing, because its AI answers are saved ones ([decision 0008](docs/decisions/0008-tour-uses-saved-ai-answers.md)).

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
| `GET /runs/{run_id}/corrected` | The corrected `.docx` |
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

Without the cookie, everything except these two, `/health` and the files of the page answers 401. That includes `/docs`. A new code signs everyone out. Why it works like this is in [decision 0010](docs/decisions/0010-access-code-and-cookie.md).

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
| The document, its name, the quotes and the typed text | 24 hours after the upload, or until **Delete now** on the Download page |
| Status, counts and decisions, with the reviewer's name and the time | 30 days |
| The run log, without file names or document text. In `backend/logs/runs.jsonl`, and on the standard output with `aws` | Until you delete it |

The app refuses a document from the 24th hour on. It deletes what is due when it starts and then every 10 minutes, so nothing is deleted while it is off. If a part cannot be deleted, it tries again. The command-line tools save to the same database, but only the running app deletes.

The first start after an update from an older version says how many documents are older than 24 hours, and deletes them. It also takes the file names out of the old lines in `logs/runs.jsonl`.

With `aws` and a name missing or wrong, the app does not start and says which one. The bucket and the table do not exist yet: Terraform will make them. The table's records are described in `backend/src/docqa/review/aws_stores.py`, and the reasons are in [decision 0009](docs/decisions/0009-keep-document-text-apart.md).

### Run a check from the command line

```bash
python scripts/check_one.py data/synthetic/dev/engagement_letter_19.docx --rules-only
```

This does not ask for the choices. It checks against Calibri 11 pt and leaves out the non-breaking space and spacing checks.

To get a corrected copy of a document with every suggested fix accepted:

```bash
python scripts/correct_one.py data/synthetic/dev/engagement_letter_19.docx corrected.docx --type us
```

It runs no AI checks, never changes the original and never overwrites a file.

## How changes are made

1. Create a branch from `develop`.
2. Write a short spec and get it approved.
3. Build it, with tests.
4. Open a pull request into `develop`.
5. Merge when the checks pass.

The full rules are in [`AGENTS.md`](AGENTS.md).
