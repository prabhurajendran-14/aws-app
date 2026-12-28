# AGENTS.md

Working rules for this repository, for people and for AI coding agents. `CLAUDE.md` imports this file, so rules are edited here only. For what the project is and how to run it, read `README.md`.

## 1. The project

AI Document QA Workflow checks Word documents for style and consistency problems. Exact checks are plain Python rules. Checks that need judgement use an LLM, whose findings must quote the document. Uncertain findings wait for a person to accept or reject them.

This repository takes the existing application ([ai-document-qa-workflow](https://github.com/prabhurajendran-14/ai-document-qa-workflow)) and runs it on AWS as a proof of concept. The aim is a small, clear system that its owner can explain from end to end. Prefer the simple option.

## 2. Where to look first

| Before you change... | Read |
|---|---|
| How parts connect, or which AWS service is used | `docs/architecture/` |
| Something that looks odd but may be deliberate | `docs/decisions/` |
| Docker, workflows, Terraform or AWS | `docs/deployment/README.md` |
| A feature already in progress | its files in `docs/specs/` and `docs/plans/` |

Open only the documents the task needs. If a change makes one of them wrong, correct it in the same pull request.

## 3. Branches

- `develop`: the default branch, with tested work. Merging here releases to AWS, in the `development` environment.
- `main`: kept for a future production version. Nothing deploys from it.
- `feature/<slug>`, `fix/<slug>`, `docs/<slug>`: where all work happens, one task per branch, started from an up-to-date `develop`.

Changes reach `develop` through a pull request only. A person merges it, never an agent.

## 4. How a task is done

1. **Spec.** Write what is needed and how we will know it works, in `docs/specs/<slug>.md`. Stop until the owner approves it.
2. **Plan.** Split the work into small steps in `docs/plans/<slug>.md`.
3. **Build.** One step at a time, with a test for each behaviour. Commit after each step.
4. **Check.** Run the checks in section 8.
5. **Pull request.** Open it into `develop`, link the spec, and list anything that was not tested.
6. **Record.** Add a decision record for any choice a reviewer might question.

A typo or a one-line fix can skip steps 1 and 2.

## 5. Pull requests and reviews

- Title: `type: short summary`, with type one of `feat`, `fix`, `docs`, `refactor`, `test`, `chore`.
- Keep each one to a single concern. Note unrelated problems in the description instead of fixing them.
- Grade review findings:
  - **Critical:** wrong results, data loss, a security problem or a broken deploy. Fix before merging.
  - **Medium:** likely to cause trouble soon. Fix before merging.
  - **Low:** everything else. May be left as a note.

## 6. Engineering and design standards

### Architecture

- Keep transport/API, domain logic, and I/O/persistence strictly separated. Domain logic must not depend directly on web frameworks, CLI parsing, or raw DB/HTTP clients.
- Validate and parse external inputs at system boundaries into explicit typed models; keep internal code strongly typed.
- Avoid hidden global state and circular imports; pass dependencies explicitly.
- Optimize for clarity and local reasoning over premature abstraction. Do not introduce wrapper classes, factories, or generics without at least two concrete callers.

### Reliability and errors

- Never swallow exceptions silently. Catch specific error types, attach actionable context, and let unrecoverable errors fail fast.
- Every external I/O call (HTTP, DB, subprocess, LLM/API) must have explicit timeouts and bounded retry/failure handling where appropriate.
- Never log secrets, tokens, or raw PII.

### Verification and changes

- Keep diffs tightly scoped to the task; do not refactor unrelated code in the same change.
- For bug fixes, add a regression test that fails before the fix and passes after.
- Before claiming work is complete, run the project's linter, typechecker, and test suite, and verify all checks pass without adding broad ignore directives.

## 7. Conventions by area

### Backend

- Python 3.11 or newer, FastAPI, LangGraph, Pydantic.
- Every check, rule or LLM, returns the same finding model.
- Prompts are versioned files. Add a new version instead of editing one that has evaluation results.
- Tests use the fake LLM backend, so they need no API key and cost nothing.

### Frontend

- React with TypeScript.
- Separate pages, reusable components, API calls and types into their own folders.
- Define colours and spacing once as theme values and reuse them.
- Show document text as text, never as HTML.
- Every control works from the keyboard and has a readable name.
- Nothing secret goes in the frontend. Anyone can read what the browser downloads.

### Infrastructure

- Terraform defines the AWS resources. Do not create or change them by hand, except for the one-off setup listed in `docs/deployment/README.md`.
- `terraform plan` runs on pull requests, at the end of the job `build`. `terraform apply` runs only in the job `deploy` of the deploy workflow, after a merge to `develop`.
- GitHub signs in to AWS with OIDC. Do not create access keys.
- Give each role only the permissions it uses.
- Estimate the monthly cost in the spec before adding a paid resource.

## 8. Checks before every commit

Run the ones for the area you changed. An area is included once its code exists.

| Area | Commands |
|---|---|
| Backend | `ruff check --no-cache .` and `pytest -q` |
| Frontend | `npm run lint`, `npm test` and `npm run build` |
| Terraform | `terraform fmt -check -recursive` and `terraform validate` |

On a pull request, GitHub runs them again in the jobs `verify`, `test` and `build`, one after the other. The merge rule on `develop` asks for these names, so do not rename them.

If a check fails, fix the cause. Do not skip the check or weaken the test.

## 9. Agents must not

- Push to `main` or `develop`, or merge a pull request.
- Start a feature before its spec is approved.
- Create, change or delete AWS resources from the command line without the owner's yes to that exact command.
- Commit secrets, `.env` files, Terraform state or AWS account IDs. This repository is public.
- Add real client or workplace documents. Test data is made up.
- Copy code or text from another company's project.
- Say something works without having run it. State what was not checked.
- Fill a gap in the requirements with a guess. Ask.
