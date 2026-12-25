# Option 1: Serverless (Lambda, SQS, DynamoDB)

**In one sentence:** the web page is static files, the checker runs only when a document arrives, and nothing is left running between uploads.

Shared parts (the changes to the checker, the non-breaking space check, the pipeline, cost assumptions) are in [comparison.md](comparison.md).

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    COG["Cognito<br/>sign-in"]
    CF["CloudFront<br/>HTTPS"]
    WEB[("S3<br/>web page files")]
    APIGW["API Gateway<br/>HTTP API, checks sign-in token"]
    API["Lambda: API<br/>FastAPI"]
    UP[("S3<br/>uploads, deleted within about a day")]
    Q["SQS queue"]
    DLQ["Dead-letter queue<br/>and alarm"]
    W["Lambda: worker<br/>the checker"]
    DB[("DynamoDB<br/>runs and findings")]
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>one Docker image"]

    U -- "1 sign in" --> COG
    U -- "2 open page" --> CF
    CF --> WEB
    CF -- "/api/*" --> APIGW --> API
    API -- "3 create run, return upload form" --> DB
    U -- "4 upload .docx directly" --> UP
    UP -- "5 file arrived" --> Q --> W
    Q -. "after repeated failures" .-> DLQ
    W -- "6 read file" --> UP
    W -- "read key" --> SSM
    W -- "7 AI checks" --> ANT
    W -- "8 save findings" --> DB
    API -- "9 read report" --> DB
    ECR -. "same image" .-> API
    ECR -. "same image" .-> W
```

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Frontend | TypeScript built with Vite, no framework, on S3 and CloudFront | The old project's browser app (`docs/app/`) already has the check, report and review layout. It currently shows recorded results; here it calls the API |
| Sign-in | Cognito, invite-only | Free at this size. API Gateway checks the token before our code runs |
| API | Python 3.13, FastAPI, on Lambda through the Mangum adapter | Keeps the existing framework |
| Worker | The existing checker on Lambda, started by SQS | Runs only when there is a document |
| Storage | S3 for uploads, DynamoDB on-demand for runs, findings and review decisions | No hourly charge for either |
| Image | One arm64 image in ECR, two start commands (API and worker) | One thing to build, scan and roll back |

No VPC is needed, so there is no NAT gateway to pay for.

## How a request flows

1. The user signs in through Cognito and the page receives a short-lived token.
2. The user picks a Word document. The page asks the API to start a run.
3. The API saves a run marked `waiting` and returns a one-time upload form. The form works for five minutes, for one file name, up to 10 MB.
4. The browser sends the file straight to S3. It never passes through the API.
5. S3 puts a message on the queue, and the queue starts the worker.
6. The worker marks the run `checking`, reads the document and runs the rule checks, including non-breaking spaces.
7. It runs the three AI checks through Anthropic.
8. It saves the findings, marks the run `done` or `failed`, and deletes the upload.
9. Meanwhile the page asks "is it ready?" every two seconds, then shows the report. Uncertain findings have Accept and Reject buttons.

**Why a queue and not one direct request?** API Gateway's HTTP API stops waiting after 30 seconds, and that limit can't be raised. The sample documents took 4 to 8 seconds, but they are only about 20 paragraphs long, and one slow AI call is allowed 60 seconds. A direct request would work in the demo and fail on real documents.

## Estimated monthly cost

Light use: 200 documents a month, 60 seconds each, 2 GB of memory.

| Item | With always-free allowances | Without them |
|---|---:|---:|
| Lambda worker (24,000 GB-seconds) | $0.00 | $0.32 |
| Lambda API (10,000 calls) | $0.00 | $0.04 |
| API Gateway | $0.01 | $0.01 |
| SQS, including idle polling | $0.00 | $0.26 |
| S3 and DynamoDB | $0.07 | $0.07 |
| ECR (about 1.5 GB) | $0.15 | $0.15 |
| Logs and 4 alarms | $0.00 | $0.70 |
| CloudFront, Cognito, Parameter Store | $0.00 | $0.00 |
| **AWS total** | **about $0.25** | **about $1.55** |

CloudFront and Cognito are shown at their free allowances in both columns. Budget **$1 to $2**. Anthropic usage is extra and the same for every option.

## Security

**Documents**
- The bucket blocks all public access, refuses plain HTTP and encrypts files at rest.
- The upload form is locked to one file name, one size limit and five minutes.
- The worker deletes the file once it has been checked. A one-day expiry rule catches anything missed. S3 runs expiry in a daily batch, so removal can take a little over a day.
- Findings quote the document, so they are confidential too. They expire after 30 days, usually within a few days of that date.
- Every record is stored under the user's ID, and the API reads only the signed-in user's records.
- Logs hold run IDs, counts and timings, never text or file names.

**Anthropic API key**
- Stored encrypted in Parameter Store (SecureString). It is set once by hand, so it is never in Git, GitHub, Terraform state or the image.
- **Only the worker's role can read it.** The internet-facing API function can't, even if it is compromised. Options 2 and 3 don't have this separation.
- Later step: remove the key altogether (see [comparison.md](comparison.md#removing-the-key-altogether)).

**Limits on abuse:** the queue runs at most two checks at once, API Gateway is throttled, and the Anthropic workspace has a monthly spend limit.

## Pros

- Close to free when idle, which a development environment usually is.
- A slow or failed check doesn't affect the web page. Failed jobs land in a queue where they can be seen and rerun.
- No servers to patch.
- Strongest separation between public code and the API key.

## Cons

- The most AWS parts to wire together and understand.
- The first request after a quiet period is slower while Lambda loads the image. This hasn't been measured.
- SQLite must be replaced with DynamoDB, and the Streamlit screen can't be reused.
- SQS can deliver a message twice, so the worker must recognise a run it has already handled.
- If the worker crashes outright, the automatic retry waits for the queue's timeout: 30 minutes, following AWS's advice of six times the function timeout. Ordinary failures are shown straight away.

## How hard is it to build?

**Medium.** Each part is small and well documented. The work is in the permissions between them, the DynamoDB design and the upload form.

Settings to get right: a five-minute worker timeout; a four-minute limit inside the checker, so it saves a partial report before Lambda stops it; and one document per message.
