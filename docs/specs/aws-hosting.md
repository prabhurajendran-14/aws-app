# Hosting on AWS

Status: Approved. Built, and live on AWS since 28 December 2026 ([results](../plans/aws-hosting.md#part-5-first-release))
Approved by and date: project owner, 27 December 2026

## The problem

This was the state before the first release: the app works on a laptop, and its code can already use S3, DynamoDB and an access code, but nothing runs on AWS. Colleagues cannot open it, and nobody has seen whether a failed release really goes back to the previous version.

The hosting itself is already approved: one container on standard ECS with Fargate ([Option 2](../architecture/02-ecs-fargate.md), [decision 0005](../decisions/0005-host-on-ecs-fargate.md)). This spec says what must be true before and after the first release. It does not choose the hosting again.

## What it must do

### 1. The app protects itself

These apply online. A laptop works as before.

- **No start without what it needs.** The app stops with a clear message when the API key is missing, or when it cannot reach its table and its bucket. ECS then keeps or restores the previous version.
- **`/health` says which version runs**, as the Git commit. It does not call Anthropic, S3 or DynamoDB, so that a short failure elsewhere does not restart a healthy container.
- **A small file cannot unpack to something huge.** A `.docx` that would unpack to more than the limit is refused before it is unpacked.
- **Only a few checks run at once.** When all places are taken, an upload is refused with "Too many documents are being checked. Try again in a minute."
- **There is a daily limit on checks**, counted in the table, so a restart does not reset it. The message says when to come back. The tour does not count, because it uses no AI.
- The page and its Help explain each new message.

### 2. One image

- It holds the built page, the API, the prompts, `config.yaml` and the two files of the tour ([list](../deployment/README.md#what-the-image-must-hold)). It has no test tools, evaluation data, databases, uploads, logs or `.env`.
- It is built for arm64 and tagged with the Git commit. A tag can never be overwritten.
- The app does not run as root.
- The same image starts on a laptop without AWS.

### 3. The AWS resources, all in Terraform

| Part | What must be true |
|---|---|
| CloudFront | HTTPS only. It adds the visitor's address, passes cookies on, and stores only the files in `/assets/` |
| Load balancer | Private. Only CloudFront can reach it |
| Container | 0.5 vCPU and 1 GB. Only the load balancer can reach it. It has 120 seconds to finish a check before it stops |
| Release | A failing release goes back by itself, and the pipeline then turns red. The last 10 images and the earlier task definitions are kept |
| Documents bucket | Private and encrypted, without versioning. AWS deletes files after a day |
| Table | Matches the keys and the expiry field in the code. No backups, because they would keep deleted text |
| Logs | Kept for 30 days |
| Secrets | The API key and the access code are in Parameter Store. The owner types them in. They are never in Git, GitHub, the image or Terraform's state |
| State | In its own private, encrypted bucket with versioning and locking |
| Budget | An email when the month's AWS cost passes the limit |

The state bucket, the image store and the pipeline's permissions come first, in a small Terraform folder of their own. The rest needs them.

### 4. Four roles, each with only what it needs

| Role | May | May not |
|---|---|---|
| Start-up (ECS) | Pull the image, read the two secrets, write logs | Open documents or results |
| Application | Use the files in the documents bucket and the records in the table | Read Parameter Store, list whole tables, touch other buckets |
| Plan (pull requests) | Read the settings of the resources, and the state | Change anything. Read a secret, a document or a record |
| Deploy (`develop` only) | Create and change this project's resources, and hand ECS the two roles above | Change its own permissions, create users or access keys, read the secrets' values |

### 5. The pipelines

| When | Steps |
|---|---|
| Pull request into `develop` | Lint and tests, image build, `terraform plan` |
| Merge to `develop` | The same tests, push the image, `terraform apply`, then compare the version in `/health` with the commit |

- Both use the same test and build files.
- Two releases never run at the same time.
- **This repository is public, so its pipeline logs are public too.** They must show no account ID, secret or email address.
- A pull request from someone else's copy of the repository gets no access to AWS. Its plan is skipped.
- Actions made by others are fixed to an exact version, by commit.
- `oidc-test.yml` is removed at once, because it prints the account ID. The deploy workflow replaces it.

### 6. The owner's part

Some steps need more rights than the pipeline has: the first small Terraform folder, the two secrets, and removing everything after the demo. The deployment guide lists each command and what it does. An agent runs none of them without the owner's yes to that exact command.

## What it won't do

- No own domain, and so no encryption between CloudFront and the container. **Made-up documents only.**
- No second environment, no automatic scaling and no accounts.
- No queue. A check is still lost when the container crashes, and the user presses **Check again**.
- No protection against a flood of requests beyond what CloudFront includes.
- No change to the checks, the prompts, the safety checks or the evaluation.

## How we will know it works

**Before AWS**, on each pull request:

1. Tests cover every rule in part 1, and a laptop still starts without any setting.
2. The image starts, passes a check of a made-up document, runs the tour, and is not root. A search finds no secret, database or evaluation data in it.
3. `terraform validate` passes, and a test compares the table's keys and expiry field in Terraform with the code.

**On AWS**, before anyone gets the address:

4. The whole journey works: code, upload, review, download, change report, Delete now. S3 and DynamoDB then hold no text of the document. This is the first test without the stand-in `moto`.
5. **A made-up `CloudFront-Viewer-Address` changes nothing.** Eleven wrong codes, each with another false address, still end with "Too many wrong codes".
6. The load balancer and the container cannot be opened from the internet.
7. **A deliberately broken image goes back by itself**, the pipeline turns red, and the old version keeps answering.
8. A release during a check: the check still finishes.
9. A document of 2,000 paragraphs is checked, and its result and download arrive within CloudFront's time limit. If not, the paragraph limit is lowered. Memory use is noted.
10. The public logs of a pull request and of a release show no account ID, secret or email address.

After the demo the owner runs `terraform destroy` and looks at the billing page. The deployment guide says how.

Results that differ from the architecture documents are corrected there.

## Cost and security

- **AWS: about $19 for two weeks, or $41 a month**, also without visitors ([estimate](../architecture/02-ecs-fargate.md#estimated-cost), not checked against a bill). The first merge that deploys starts the cost.
- **AI:** a check cost about $0.002 in the evaluation, with short documents. A long one may cost up to about $0.20, which is an estimate. At 50 checks a day that is about $0.10 on a normal day and about $10 on the worst.
- The monthly spend limit in the Anthropic workspace is the last safeguard. The owner sets it by hand.
- The container that faces the public also holds the API key. That is accepted in decision 0005.
- Anyone can find the address in the public logs. The access code keeps them out.

## Build order

Each is its own branch and pull request, with a short plan first.

| # | Branch | What | Needs |
|---|---|---|---|
| 1 | `feature/hosting-safeguards` | Part 1 | This spec |
| 2 | `feature/container-image` | Part 2 | This spec |
| 3 | `feature/terraform` | Parts 3 and 4 | This spec |
| 4 | `feature/pipelines` | Part 5 | 1, 2 and 3 merged, and the owner's steps |
| 5 | `docs/first-release` | The tests on AWS and what they showed | 4 |

Numbers 1, 2 and 3 do not depend on each other and can be built at the same time. Nothing in them costs money: the cost starts with number 4.

## Decided by the owner

27 December 2026:

1. **Checks per day:** 50 for everyone together.
2. **Checks at once:** 2, because the container is small.
3. **Largest unpacked size:** 50 MB, for a file of at most 10 MB. It is tested with real-looking documents.
4. **Budget alert:** an email at $30 in a month. The owner types the address in once, in the first Terraform folder. It then never reaches GitHub, which is safer than the GitHub secret suggested at first.
5. **No Langfuse on AWS.** The owner has no account there, so AWS needs only two secrets. This replaces the first answer of the same day, to keep it on. The code for it stays in the backend and is off without keys.
6. **No end date.** The app goes live as soon as it is ready. The owner removes it by hand after the demo, and until then it costs about $41 a month.
