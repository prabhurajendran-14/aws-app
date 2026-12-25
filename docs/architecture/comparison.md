# Comparison and recommendation

**Recommendation: build [Option 1, serverless](01-serverless-lambda.md).** It is the cheapest at light use, handles slow checks properly and keeps the Anthropic key away from public-facing code. The price is more AWS parts to connect.

If a working demo soon matters more than anything else, choose [Option 3](03-single-ec2.md).

Prices are eu-west-2 list prices from AWS's public price list, read on 25 December 2026, in US dollars before VAT.

## Side by side

| | [1. Serverless](01-serverless-lambda.md) | [2. ECS Express](02-ecs-express.md) | [3. One EC2 server](03-single-ec2.md) |
|---|---|---|---|
| Frontend | TypeScript page on S3 and CloudFront | Same page, served by FastAPI | Existing Streamlit app |
| Backend | FastAPI and worker on Lambda | FastAPI on Fargate | Streamlit on EC2 |
| Storage | S3 and DynamoDB | S3 and DynamoDB | SQLite on disk |
| **AWS cost a month** | **$1 to $2** | **about $48** | **about $21** |
| Cost with no users | Almost nothing | The same | The same |
| If a check is slow | Waits in a queue | Fine, in the background | Fine, the page waits |
| If the app restarts during a check | Retried automatically | Lost, user retries | Lost, user retries |
| Who can read the Anthropic key | Worker only | The public-facing app | Everything on the server |
| Server care | None | None | Yours |
| Needs a domain name | No | No | Yes |
| Reuse of existing code | Checker | Checker, most of the API | Checker, screens, database |
| Difficulty | Medium | Low to medium | Low |

**Anthropic usage is the same for all three.** The recorded evaluation averaged $0.0017 a document, so 200 similar documents cost about $0.35. Those samples are only about 20 paragraphs long. If real documents cost ten times as much, it would be about $3.50.

**Light use** here means 200 documents a month, 1 MB and 60 seconds each, a handful of users, and 730 hours for anything always on.

## Why Option 1

1. **The work comes in short bursts.** A check lasts seconds or minutes, with hours of nothing in between. Paying per second suits that. Options 2 and 3 mostly pay for waiting.
2. **Checks are slow and depend on someone else's service.** The checker can retry each AI call up to three times, with 60 seconds allowed per attempt. A queue is the standard answer: accept the job, answer the user, finish in the background, and keep failures visible.
3. **The riskiest code is kept apart.** The app opens files from users and holds a key that costs money. In Option 1 the public API can't read that key.
4. **It stays cheapest well beyond light use.** With the assumptions above, Option 1 would need roughly 16,000 documents a month before its AWS bill matched Option 3's.

## Questions a senior engineer may ask

**"Isn't this over-engineered for 200 documents a month?"**
It has more parts, but each one does a job the app needs, and none runs when idle. Option 3 is simpler to build but needs updates, backups and a clean-up job. If the app were a two-week demo, Option 3 would be the better choice.

**"Why not one Lambda that does everything in a single request?"**
API Gateway's HTTP API gives up after 30 seconds and that can't be raised. Sample documents took 4 to 8 seconds, but one slow AI call can take 60. It would pass the demo and fail on real files.

**"Why DynamoDB and not Postgres?"**
The app needs three lookups: my runs, one run with its findings, and one finding to review. None needs joins. An always-on database would cost more than the rest of Option 1 together. If reporting across all users becomes important, revisit this.

**"What about cold starts?"**
They affect the first request after a quiet period. The slow part, loading the checker, happens in the worker while the user already sees "checking". It hasn't been measured, so measure it before paying for anything to reduce it.

**"Aren't you locked in to AWS?"**
At the edges, yes. The checker stays plain Python with no AWS code in it, and the same image can run on Fargate or a server. Moving would mean rewriting the storage and start-up code, not the checks.

**"What stops someone running up the bill?"**
Invite-only sign-in, two checks at a time, 30 AI calls per document, a spend limit on the Anthropic workspace and an AWS budget alert.

**When would Option 1 be the wrong choice?** If checks regularly took longer than Lambda allows, if use were heavy all day, or if keeping the Streamlit screen were a requirement.

## What was ruled out

| Idea | Reason |
|---|---|
| App Runner | Closed to new customers |
| Kubernetes (EKS) | Far too much to run for one small app |
| Streamlit on Lambda | Streamlit needs a long-lived connection, which doesn't suit Lambda |
| A paid firewall (AWS WAF) from day one | A fixed monthly charge for an invite-only development site; add it before opening to the public |

## What the existing project does

Based on `ai-document-qa-workflow` at commit `c8a4f02`. It checks Word documents with five exact rules (fonts, headings, leftover markup, numbering, placeholders) and three AI checks using Claude Haiku 5.5 (defined terms, cross-references, party names). Each finding must quote the document word for word. Confident findings go in the report and uncertain ones wait for a person.

It uses Python, python-docx, LangGraph, Pydantic, FastAPI, Streamlit and SQLite.

### What must change for AWS

| Today | Problem on AWS | Change |
|---|---|---|
| Results go to SQLite and a log file in the project folder | Lambda's disk is read-only apart from `/tmp`, and container disks are temporary | Move saving behind a storage interface. Option 3 keeps SQLite |
| `run_logging.py` runs the check and also saves it | Mixes logic and storage, against this repo's `AGENTS.md` | Split them |
| No sign-in; anyone can list every run | Documents are confidential and checks cost money | Add Cognito and an owner on every run |
| The API key comes from a `.env` file | There is no `.env` in AWS | Read it from Parameter Store |
| A missing key silently gives a rules-only report | A broken deployment would look healthy | Fail clearly, and raise an alarm |
| The upload request waits for the whole check | Long checks hit time limits | Run in the background (Options 1 and 2) |
| No overall time limit for a check | 30 calls at 60 seconds each could take half an hour | Add a limit and return a partial report |
| The size limit covers only the zipped file | A small `.docx` can unpack to something huge | Limit the unpacked size too |
| Settings and prompts are found relative to the source folder | Breaks when installed as a package in an image | Package them with the code |
| One requirements file, including test tools and Streamlit | Large image | Separate runtime and development packages |
| No Dockerfile, type checker or Terraform | Required here | Add them |

**Long documents need testing.** Each AI check has at most 8 turns and reads up to 60 paragraphs at a time. If it reads one block per turn, it runs out after about 420 paragraphs, although files of up to 2,000 are accepted. It then reports that check as failed. The samples never reach this.

**Not covered by the checker today:** text in tables, headers, footers and footnotes. Real contracts often use tables.

## The new check: missing non-breaking spaces

A non-breaking space keeps two words on the same line, so "clause 4" never splits with "4" starting the next line.

It should be a **rule, not an AI check**: the character is either there or it isn't. That makes it free, exact and easy to test. It fits the existing rule format, and the current quote check already accepts either kind of space.

| Pattern | Example | Proposed default |
|---|---|---|
| Reference and number | clause 4, Schedule 2 | On |
| Day and month | 25 December | On |
| Number and unit | 10 kg, £5 million | On |
| Title and name | Mr Smith | On |
| Number and period | 30 days | **Your decision** |

Three things found by testing these patterns on the 40 sample documents:

- **It will be noisy.** The samples contain no non-breaking spaces at all, and the patterns match 248 times: 94 references, 76 dates and 78 periods. That is about six per document in very short documents. Findings should be low severity and grouped into one expandable line in the report.
- **The difference is invisible.** The report must show a marker, such as `clause°4`, or the finding will look like a mistake.
- **The test data needs updating.** Documents now labelled "clean" would all be flagged, so the evaluation needs new labels and some examples with correct spacing.

## The same for every option

### Pipeline

- **Every change:** lint, type check, tests, image build and Terraform validation. No AWS access is needed.
- **On `develop`:** GitHub signs in to AWS with OIDC, pushes the image to ECR tagged with the commit, and Terraform deploys that exact image. Rolling back means deploying an earlier commit.
- The OIDC sign-in already works: the test workflow has passed twice using the `development` environment. The role's permissions weren't visible from here and will probably need extending.
- Terraform state goes in a private, encrypted S3 bucket with locking. That bucket and the ECR repository are created first, in a small separate Terraform folder, because the app can't deploy until an image exists.

### Documents leave the UK

Everything in AWS stays in eu-west-2 apart from the web page files CloudFront caches. **The document text sent to Anthropic does not.** Anthropic currently offers only "global" or "US" processing and US storage, and deletes API data within 30 days by default. That is fine for test documents. For real client documents, get approval first.

### Removing the key altogether

Anthropic supports signing in with an AWS role instead of a stored key (Workload Identity Federation). AWS issues a short-lived token, so there is no secret to leak or rotate. I suggest starting with the key in Parameter Store, because it is simpler to get working, then switching as a separate change.

## What is estimated, not measured

- 60 seconds and 2 GB per check are deliberately cautious guesses. Measure them with real documents.
- Cold start time and final image size are unknown until the image exists.
- Free allowances assume nothing else in the AWS account is using them.

## Decisions needed before building

1. Which option?
2. Should "30 days" and similar periods need a non-breaking space?
3. Are 30 days of stored findings and invite-only sign-in right?

## Sources

- [AWS public price list](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html)
- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/), [Cognito pricing](https://aws.amazon.com/cognito/pricing/), [Lambda pricing](https://aws.amazon.com/lambda/pricing/)
- [ECS Express Mode resources](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html), [App Runner availability change](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html)
- [Using SQS with Lambda](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html)
- [Anthropic data residency](https://platform.claude.com/docs/en/manage-claude/data-residency), [data retention](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), [sign-in from AWS without a key](https://platform.claude.com/docs/en/manage-claude/wif-providers/aws)
