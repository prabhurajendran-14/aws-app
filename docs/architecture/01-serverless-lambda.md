# Option 1: Serverless (Lambda)

**Status: alternative, not proposed.** Kept for comparison with [Option 2](02-ecs-fargate.md).

**In one sentence:** the React page is static files, the checks run only when a document arrives, and nothing is left running in between.

Shared parts (services explained, code changes, pipeline, visitor access) are in [comparison.md](comparison.md).

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    CF["CloudFront<br/>HTTPS address"]
    WEB[("S3<br/>React page")]
    GW["API Gateway"]
    API["Lambda: API<br/>FastAPI"]
    UP[("S3<br/>uploads, deleted after the check")]
    W["Lambda: worker<br/>LangGraph workflow"]
    DB[("DynamoDB<br/>runs, findings, decisions")]
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>Docker image"]

    U -- "1 open page" --> CF --> WEB
    CF -- "/api" --> GW --> API
    API -- "2 create run" --> DB
    U -- "3 upload directly" --> UP
    UP -- "4 file arrived" --> W
    W -- "read key" --> SSM
    W -- "5 AI checks" --> ANT
    W -- "6 save findings" --> DB
    API -- "7 read report" --> DB
    ECR -. "same image" .-> API
    ECR -. "same image" .-> W
```

This is simpler than the first draft: the separate queue and Cognito are gone. S3 can start the worker directly, and Lambda has its own queue and retries, which is enough for a demo.

## How a request flows

1. The user opens the CloudFront address and enters the access code. The React page comes from S3.
2. The page asks the API to start a run. The API saves it as `waiting` and returns a one-time upload form, valid for five minutes and 10 MB.
3. The browser sends the document straight to S3. It can't go through the API, because Lambda accepts at most 6 MB in one request.
4. The new file starts the worker.
5. The worker runs the existing LangGraph workflow: the rule checks and the three AI checks.
6. It saves the findings, marks the run `needs_review` or `final`, and deletes the document.
7. The page asks "is it ready?" every two seconds, then shows the report with Accept and Reject buttons.

**Why two Lambda functions?** API Gateway stops waiting after 30 seconds, and one slow AI call is allowed 60. Short documents would work and longer ones would fail.

## Where results are stored

In **DynamoDB**: one table for runs, findings and review decisions.

- SQLite can't stay. Lambda has no lasting disk of its own.
- The Word document is held in a private, encrypted S3 bucket until the check ends. A one-day expiry rule removes anything missed.
- Findings quote the document, so they expire after 30 days. `terraform destroy` removes the table.

## How the API key is protected

- It is stored encrypted in Parameter Store. The owner types it in once, so it is never in Git, GitHub, the image or Terraform state.
- **Only the worker's role can read it.** The API, which faces the internet, can't. This is the strongest protection of the three options.

## How it gets HTTPS

CloudFront gives an address such as `https://d1234abcd.cloudfront.net`, with a certificate. **No domain is needed.** API Gateway and S3 also use HTTPS, so the whole route is encrypted.

## Deployment and rollback

The pipeline pushes the image to ECR and Terraform publishes a new numbered version of each function. An alias, which is a named pointer, decides which version is live.

**Rollback is possible, but we would have to build it:**

1. Publish the new version without making it live.
2. The pipeline calls it and checks the answer.
3. If it passes, move the alias. If not, leave the alias alone, so users never see the faulty version.

Two things need care. The React files in S3 are released separately, so they need their own way back. Terraform and the pipeline script must also not both control the alias. AWS CodeDeploy can automate part of this, at the price of another service to explain.

## Which code must change

On top of the [changes every option needs](comparison.md#code-changes-every-option-needs):

| File today | Change | Size |
|---|---|---|
| `storage.py` | Replace the SQLite functions with DynamoDB ones | Large |
| `api.py` | Replace the upload with "create a run and return an upload form" | Medium |
| New worker file | Take the S3 event, run the check, save the result, ignore a repeated event | Medium |
| New adapter | Let FastAPI run on Lambda (the Mangum library) | Small |
| `config.py` | Read the key from Parameter Store in code | Small |

The parser, rules, prompts, guardrails and LangGraph workflow stay as they are.

## Estimated cost

Light use: 200 documents a month, 60 seconds each, 2 GB of memory, ignoring Lambda's free allowance.

| Item | 2 weeks | 1 month |
|---|---:|---:|
| Lambda | $0.18 | $0.36 |
| API Gateway, S3 and DynamoDB | $0.04 | $0.08 |
| ECR, logs, alarms | $0.25 | $0.50 |
| CloudFront (within the free allowance) | $0.00 | $0.00 |
| **AWS total** | **under $1** | **about $1** |

With no visitors it costs almost nothing.

## Pros

- By far the cheapest, and it can be left running after the demo.
- Best protection for the API key.
- A crashed check is retried automatically.
- No server to patch.

## Cons

- The most parts to connect and explain.
- The most code changes.
- Automatic rollback has to be built and tested by us.
- The first request after a quiet period is slower while Lambda loads the image. In a demo, that is the request people watch. It has not been measured.
- S3 can send the same event twice, so the worker must recognise a run it has already handled.

## How hard is it to build?

**Medium to high.** Each part is small. The work is in the permissions between them, the upload form and the rollback script.
