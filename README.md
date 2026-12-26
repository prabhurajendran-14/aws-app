# AI Document QA Workflow on AWS

A proof of concept that runs the [AI Document QA Workflow](https://github.com/prabhurajendran-14/ai-document-qa-workflow) as a web application on AWS, deployed automatically from GitHub.

## Purpose

Checking a Word document by hand before it goes out is slow, and small problems are easy to miss. This application checks fonts, headings, numbering, leftover markup, placeholders, defined terms, cross-references and party names, then shows a report. Uncertain findings go to a person to accept or reject.

The checks were built and evaluated in the original project. This repository adds the hosting, the deployment pipeline and a new web front end.

## Status

| Area | State |
|---|---|
| GitHub to AWS sign-in (OIDC) | Done, tested |
| Architecture | Options drafted, awaiting approval |
| Application code | Not copied in yet |
| React front end | Not started |
| Docker images | Not started |
| Terraform | Not started |
| Pull request and deploy pipelines | Not started |
| Non-breaking space and spacing checks | In the backend, through `POST /check`. Not in a front end yet |

Update this table in the pull request that changes it.

## Architecture

Not final. The options and the comparison are in [`docs/architecture/`](docs/architecture/). Once one is approved, its diagram goes here.

## Tech stack

| Part | Technology | State |
|---|---|---|
| Backend | Python, FastAPI, LangGraph | Exists in the original project |
| LLM | Claude, through the Anthropic API | Exists in the original project |
| Front end | React, TypeScript | Planned |
| Packaging | Docker, Amazon ECR | Planned |
| Hosting | AWS, London region (`eu-west-2`) | Service to be decided |
| Infrastructure | Terraform | Planned |
| Pipeline | GitHub Actions with OIDC | Sign-in works |

## Repository layout

| Path | What it holds |
|---|---|
| `AGENTS.md` | Working rules for people and AI agents |
| `docs/architecture/` | How the system fits together |
| `docs/decisions/` | Why we chose what we chose |
| `docs/deployment/` | How it gets to AWS |
| `docs/specs/` | What each feature must do |
| `docs/plans/` | The steps to build each feature |
| `.github/` | Workflows and the pull request template |

`backend/`, `frontend/` and `infra/` are added when their code arrives.

## Quick start

There is no application code here yet. To try the checker now, use the [browser demo](https://prabhurajendran-14.github.io/ai-document-qa-workflow/app/).

## How changes are made

1. Create a branch from `develop`.
2. Write a short spec and get it approved.
3. Build it, with tests.
4. Open a pull request into `develop`.
5. Merge when the checks pass.

The full rules are in [`AGENTS.md`](AGENTS.md).
