# Hosting on AWS: plan

Spec: [../specs/aws-hosting.md](../specs/aws-hosting.md)
Status: Finished. The app has been live on AWS since 28 December 2026.

**Goal:** the app is live on AWS, a failed release goes back by itself, and the tests of the spec have been run there.

## What all parts agree on

A part may not change this table alone, because the others are built against it.

| Subject | Agreed |
|---|---|
| Names | Everything on AWS begins with `docqa-dev`. Region `eu-west-2` |
| Folders in the image | `/app/backend` (working folder) and `/app/frontend/dist`, as in the repository, so no path setting is needed |
| Command | `uvicorn docqa.api:app --host 0.0.0.0 --port 8000 --no-proxy-headers --timeout-keep-alive 135`, as the main process. The load balancer keeps idle connections for 130 seconds, so the container must keep them longer |
| Image | arm64, Python 3.14, not root, tag = full Git commit |
| Version | The build argument `VERSION` becomes the environment variable `DOCQA_VERSION`. `/health` returns it as `version`, or `null` when it is not set |
| Health check | `GET /health` gives 200. It calls nothing outside the container |
| Settings of the container | `DOCQA_STORAGE=aws`, `DOCQA_BUCKET`, `DOCQA_TABLE`, `AWS_DEFAULT_REGION` |
| Secrets, from Parameter Store | `/docqa-dev/anthropic-api-key` → `ANTHROPIC_API_KEY`, `/docqa-dev/access-code` → `DOCQA_ACCESS_CODE` |
| Table | Keys `run_id` and `part`, both text. Expiry field `expires_at`. Paid per request |
| Daily counter | In the same table: `run_id` = `CHECKS-PER-DAY`, `part` = the UTC date, with `expires_at` |
| Permissions of the application role | Table: `GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`, `ConditionCheckItem`. Bucket: `GetObject`, `PutObject`, `DeleteObject`, `ListBucket`. The check at the start uses only these |
| Requirements files | `requirements.txt` is what the app needs. `requirements-dev.txt` includes it and adds the test tools |

## Who changes which files

Two parts never change the same file, except `README.md`, where each has its own lines.

| Part | Branch | Files |
|---|---|---|
| 1. Safeguards | `feature/hosting-safeguards` | `backend/src`, `backend/tests`, `backend/config.yaml`, `frontend/src`, `docs/known-limits.md`. README: the sections about running and settings |
| 2. Image | `feature/container-image` | `Dockerfile`, `.dockerignore`, `scripts/check-image.sh`, `backend/requirements*.txt`. README: Install, and the row "Docker images" |
| 3. Terraform | `feature/terraform` | `infra/`, `docs/deployment/README.md`, `docs/decisions/0011-*.md`. README: nothing |
| 4. Pipelines | `feature/pipelines` | `.github/workflows/`, `docs/deployment/README.md`, the rest of the README |
| 5. First release | `docs/first-release` | The documents that the tests on AWS prove wrong |

## Part 1: Safeguards in the app

- [x] Online, no start without an API key, or when the table or the bucket cannot be used. The message names what is missing, and no secret.
- [x] `/health` returns `version`.
- [x] A `.docx` that would unpack to more than 50 MB is refused before it is unpacked. The sizes written in the file can be false, so reading also stops at the limit.
- [x] At most 2 checks at once and 50 a day, both in `config.yaml`, both only online. A place is given back when a check fails too. The daily number is raised in one step in the table, so two uploads cannot take the last place together. "Check again" counts. The tour does not.
- [x] Refused uploads answer 429 with a plain sentence, save nothing, and are explained on the Help page.

## Part 2: The image

- [x] `requirements-dev.txt`, and the README says to install it.
- [x] A `Dockerfile` in stages: Node builds the page, Python holds the app. Base images are fixed by digest.
- [x] `.dockerignore` lets in only what is needed, so a new file stays out unless someone adds it.
- [x] `scripts/check-image.sh IMAGE` starts the image without AWS, checks a made-up document, runs the tour, and fails when it runs as root or holds anything from the "has no" list of the spec.

## Part 3: Terraform

- [x] `infra/bootstrap`, applied once by the owner: the state bucket, the image store, all four roles, and the budget. The two roles of the container are here too, so **the pipeline needs no right to create or change a role**. The email address is typed in by the owner and never reaches GitHub.
- [x] `infra/app`, applied by the pipeline: network, load balancer, CloudFront, ECS, documents bucket, table and logs. Input: `image_tag`. Outputs: the address, and what the pipeline needs.
- [x] Release settings: `deployment_circuit_breaker` with rollback, `wait_for_steady_state`, `skip_destroy`, `stopTimeout` 120, one container, and two during a release.
- [x] A test in `infra/` compares keys, expiry field and names with this plan and the code.
- [x] The guide lists the owner's commands, one by one, with what each does, its cost and how to undo it. It ends with removing everything.
- [x] Decision 0011: why the roles are in the first folder.

## Part 4: Pipelines

- [x] `checks.yml` (lint, tests, `terraform validate` and its tests), used by `pull-request.yml` and `deploy.yml`. The image is not in it: a release pushes the same image that it has just checked, so both build it in their own job.
- [x] The plan on pull requests uses the read-only role, and is skipped for other people's copies.
- [x] Logs show no account ID, secret or address of a person. The logs of pull request #26 and of its release were searched on 28 December 2026: no account ID, key, email address or address of the app was found.
- [x] After `apply`, `/health` must return the new commit, and the access code must be asked for: `scripts/check-release.sh`.
- [x] The role addresses are GitHub secrets, not variables, because GitHub prints a variable in the log. The account ID is masked as well.

## Part 5: First release

- [x] The owner ran the first commands from the guide.
- [x] The first release, on 28 December 2026. No permission was missing.
- [x] The tests on AWS from the [spec](../specs/aws-hosting.md#how-we-will-know-it-works), done by the owner on the same day. All passed. The [README](../../README.md#what-was-tested-on-aws) has the results.
- [x] What they showed is in the documents.

More about some of them:

| Test in the spec | What was done |
|---|---|
| 5. False visitor addresses | Twelve wrong codes, each with another address: ten answers 401, then 429 |
| 6. Not open from the internet | One direct request to the load balancer and two to the container. All three timed out |
| 7. A broken image | The release of #24. ECS went back after about 10 minutes and the pipeline turned red. #25 removed the fault |
| 8. A release during a check | Twice: with a forced new deployment, and with 400 paragraphs during the release of #26 |
| 9. A long document | 1,950 paragraphs with Calibri 11, not 2,000. The check took 7 seconds, Review 2, "Accept all fixes" 4 and the Download page 5. CloudFront is set to wait 120 seconds, so the limit was not lowered. The container used at most 25% of its 1 GB |

**Not tried on AWS:** the deletion after 24 hours, the limits of 2 checks at once and 50 a day, and a long document that needs a new font on every paragraph (Arial 10). With the container's size on a laptop, that document used 172 MB, and its slowest step took 16 seconds.

## Problems we hit

- **The sign-in test printed the AWS account ID in public logs** (before part 1), at every merge to `develop`. The workflow is removed in its own pull request, `fix/account-id-in-logs`, and the deploy workflow will sign in without printing it.
- **Uvicorn closes an idle connection after 5 seconds** (part 3), and the load balancer keeps it for 130. A visitor would sometimes have got an error for no reason. The agreed command now sets 135.
