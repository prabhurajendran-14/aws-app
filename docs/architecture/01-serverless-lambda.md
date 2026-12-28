# Option 1: Serverless (Lambda)

**Status: alternative, not chosen.** Kept for comparison with [Option 2](02-ecs-fargate.md), which was approved.

**In one sentence:** the React page is static files, the checks run only when a document arrives, and nothing is left running in between.

Shared parts (services explained, code changes, pipeline, visitor access) are in [comparison.md](comparison.md).

## Diagram

![Option 1: GitHub Actions and Terraform deploy a serverless application on AWS](diagrams/01-serverless-lambda.png)

[Editable draw.io file](diagrams/01-serverless-lambda.drawio). Badges 1 to 9 are the request flow below. Badges D1 to D11 are the [deployment](#deployment-and-rollback). CloudWatch is drawn for logs only. Its alarms, and the IAM roles the running application uses, are not drawn.

This is simpler than the first draft: the separate queue and Cognito are gone. S3 can start the worker directly, and Lambda has its own queue and retries, which is enough for a demo.

## How a request flows

1. The user opens the CloudFront address and enters the access code. The React page comes from S3.
2. The user picks a document type and a font. The page asks the API to start a run. The API saves it as `waiting` and returns a one-time upload form, valid for five minutes and 10 MB. The file is stored under the run ID, not under its own name.
3. The browser sends the document straight to S3. It can't go through the API, because Lambda accepts at most 6 MB in one request.
4. The new file starts the worker.
5. The worker reads the API key and the document, then runs the existing LangGraph workflow: the rule checks and the three AI checks.
6. It saves the findings and marks the run `needs_review` or `final`. The document stays in S3.
7. The page asks "is it ready?" every two seconds, then shows the document with its findings highlighted. The user accepts or rejects fixes, types a replacement, marks the other findings, and can undo any of it. The API reads the original from S3 each time.
8. For a download, the API builds the corrected copy from the original and the accepted changes, and checks it. If a safety check fails, there is no file and the page says why. Otherwise the API saves the copy in the same bucket. The browser fetches it with a link that works for five minutes. It can't come back through the API, because Lambda's 6 MB limit covers replies too.
9. "Delete document" removes the document, the corrected copy, the quotes, the typed text and the file name at once. Otherwise they are removed automatically, as described below.

**Why two Lambda functions?** API Gateway stops waiting after 30 seconds, and one slow AI call is allowed 60. Short documents would work and longer ones would fail.

## Where results are stored

Results are in **DynamoDB**: one table for runs, findings and review decisions. SQLite can't stay, because Lambda has no lasting disk of its own.

The Word document is in a **private, encrypted S3 bucket**, separate from the React page and the Terraform state. It is kept for about 24 hours, so the user can undo fixes and download a corrected copy.

- **The original is never changed.** The app saves each decision and builds the corrected copy from the original every time, so an undo only leaves a change out.
- **"Delete document"** deletes the document, any corrected copy, the quotes, the typed text and the file name straight away.
- **Automatic deletion:** a one-day S3 rule deletes the files. In DynamoDB, the quotes, typed text and file name get a 24-hour expiry. DynamoDB expires whole records, so they must be stored apart from the status, counts and decisions.
- **AWS deletes late.** S3 counts the day from the next midnight UTC, so a file can last up to about 48 hours. A corrected copy's day starts when it is built, so it can last up to about three days after the upload. DynamoDB can take a few days. The app must therefore refuse to show or download anything older than 24 hours, even if it still exists.
- **Versioning stays off** for this bucket. With it on, a deleted document would survive as an old version.
- **Kept for 30 days:** the run's status, counts and decisions, meaning which check, what was decided, by whom and when. No quotes, typed text or file name.
- `terraform destroy` removes the table. It removes the bucket only if `force_destroy` is set, because S3 won't delete a bucket that still holds files.

## Who may do what

| Role | May | May not |
|---|---|---|
| API function | Add, read and delete files in the documents bucket. Read, write and delete in the table. Read the access code | Read the Anthropic key |
| Worker function | Read uploaded documents. Read and write the table. Read the Anthropic key | Add or delete documents |

- Both functions may also write logs to CloudWatch.
- Upload and download links are signed by the API's role, so they can never do more than that role can.
- The bucket accepts browser uploads only from the site's own address.
- Uploads and corrected copies go in separate folders, and only the uploads folder starts the worker. Otherwise each corrected copy would start a new check.

## How the API key is protected

- It is stored encrypted in Parameter Store. The owner types it in once, so it is never in Git, GitHub, the image or Terraform state.
- **Only the worker's role can read it.** The API, which faces the internet, can't. This is the strongest protection of the three options.

## How it gets HTTPS

CloudFront gives an address such as `https://d1234abcd.cloudfront.net`, with a certificate. **No domain is needed.** API Gateway and S3 also use HTTPS, so the whole route is encrypted.

## Deployment and rollback

GitHub Actions runs the pipeline and Terraform defines the AWS resources. The steps every option shares (D1 to D6) are in [comparison.md](comparison.md#pipeline).

The pipeline pushes the image to ECR and Terraform publishes a new numbered version of each function (D7, D8). An alias, which is a named pointer, decides which version is live.

**Rollback is possible, but we would have to build it (D9):**

1. Publish the new version without making it live.
2. The pipeline calls it and checks the answer.
3. If it passes, move the alias. If not, leave the alias alone, so users never see the faulty version.

The pipeline then copies the built React page to its S3 bucket (D10) and checks the live address (D11).

Two things need care. The React files in S3 are released separately, so they need their own way back. Terraform and the pipeline script must also not both control the alias. AWS CodeDeploy can automate part of this, at the price of another service to explain.

## Which code must change

Reviewing, undo, typed replacements and the corrected copy already work, in `review/` and the API. On top of the [changes every option needs](comparison.md#code-changes-every-option-needs):

| File today | Change | Size |
|---|---|---|
| `review/stores.py`, `storage.py` | Add S3 and DynamoDB versions, as listed under [Storage in S3 and DynamoDB](comparison.md#storage-in-s3-and-dynamodb) | Medium to large |
| `api.py`: `POST /check` | Replace the upload with "create a run and return an upload form" | Medium |
| `api.py`: `GET /runs/{run_id}/corrected` | It sends the file itself today. Save the copy in S3 and return a download link instead | Small |
| New worker file | Take the S3 event, run the check, save the result, ignore a repeated event | Medium |
| New adapter | Let FastAPI run on Lambda (the Mangum library) | Small |
| `config.py` | Read the key from Parameter Store in code | Small |

The parser, rules, prompts, guardrails, LangGraph workflow and review logic stay as they are.

**Test long documents early.** The review and the corrected copy now run inside the API function, so API Gateway's 30-second limit and Lambda's 6 MB reply limit apply to them. See [the measurements so far](comparison.md#long-documents-need-testing).

## Estimated cost

Light use: 200 documents a month, 60 seconds each, 2 GB of memory, ignoring Lambda's free allowance.

| Item | 2 weeks | 1 month |
|---|---:|---:|
| Lambda | $0.18 | $0.36 |
| API Gateway, DynamoDB and S3, including kept documents | $0.04 | $0.08 |
| ECR, logs, alarms | $0.25 | $0.50 |
| CloudFront (within the free allowance) | $0.00 | $0.00 |
| **AWS total** | **under $1** | **about $1** |

Keeping the documents adds less than one cent a month, even if all 200 are 10 MB and have a corrected copy. Building those copies uses a little more Lambda time, not measured, which should be a few cents at most.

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
- The upload and the download both bypass the API, so S3 needs its own browser access rule and short-lived links.
- S3 can send the same event twice, so the worker must recognise a run it has already handled.

## How hard is it to build?

**Medium to high.** Each part is small. The work is in the permissions between them, the upload form, the download link and the rollback script.
