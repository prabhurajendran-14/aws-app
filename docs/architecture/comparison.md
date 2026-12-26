# Comparison and recommendation

**Status: proposed, awaiting approval.** Nothing gets built until the architecture is approved.

**Proposed: [Option 2, standard ECS on Fargate](02-ecs-fargate.md), not ECS Express Mode.** For a two-week demo it costs about $19, and it is the only option where AWS rolls back a failed release by itself.

The plan is to switch it off when the demo is finished. **If that changes and it stays online, [Option 1, serverless](01-serverless-lambda.md) is the better choice.** It costs about $1 a month instead of $41, protects the API key better and retries a crashed check.

Prices are eu-west-2 list prices from AWS's public price list, read on 25 December 2026, in US dollars before VAT. Two weeks is 336 hours and a month is 730.

## Side by side

| | [1. Serverless](01-serverless-lambda.md) | [2. ECS Fargate](02-ecs-fargate.md) (proposed) | [3. One EC2 server](03-single-ec2.md) |
|---|---|---|---|
| **AWS cost, 2 weeks** | **under $1** | **about $19** (Express $22) | **about $9** |
| **AWS cost, 1 month** | **about $1** | **about $41** (Express $48) | **about $20** |
| **Automatic rollback** | Pipeline script we write | **Built into ECS** | Server script we write |
| React page served from | S3 and CloudFront | The FastAPI container | The FastAPI container |
| Results stored in | DynamoDB | DynamoDB | SQLite on the server |
| Document kept for about 24 hours in | Private S3 bucket | Private S3 bucket | Folder on the server's disk |
| Automatic deletion by | S3 and DynamoDB expiry | S3 and DynamoDB expiry | Daily job we write |
| "Delete now" | Yes | Yes | Not included |
| HTTPS from | CloudFront | CloudFront | Caddy and Let's Encrypt |
| Needs a domain | No | No | No, but better with one |
| Who can read the API key | The worker only | The one container | Everything on the server |
| If the app crashes during a check | Retried automatically | Lost, user retries without a new upload | Lost, user retries without a new upload |
| Application code changes | Most | Medium | Fewest |
| Server to look after | No | No | Yes |
| Deployed by | GitHub Actions and Terraform | GitHub Actions and Terraform | GitHub Actions, Terraform and a script |
| All in Terraform | Yes, apart from switching versions and copying the React page | Yes | Server only, not releases |
| Difficulty | Medium to high | Medium | Low to medium |

**Anthropic usage is extra and the same for all three.** The recorded evaluation averaged $0.0017 a document, so 200 similar documents cost about $0.35. Those samples are only about 20 paragraphs long, so expect more for real ones.

**Keeping documents for a day barely changes the cost.** S3 in London is $0.024 per GB a month. Even 200 documents of 10 MB, each with a corrected copy, come to less than one cent a month. In Option 3 they use disk space already paid for.

## Is ECS really the right choice?

For this demo, yes. It is not the best at everything:

- **It is the most expensive.** Over two weeks that is $10 to $18 more than the others, which is small next to the time saved on a rollback script. Over a year it would be nearly $500, which is hard to justify for one small application.
- **It is not the least work.** Option 3 keeps SQLite, but then needs a server set-up and a rollback script.
- **It is not the safest for the key.** Option 1 is.

It wins on what you asked for: Docker images in ECR, everything in Terraform, and automatic rollback, with no custom deployment code. It is also easy to explain from end to end.

**What changed since the first draft?** That recommended serverless for an application that stays online, and named the EC2 server as the better choice for a two-week demo. Two of your decisions change that. React replaces Streamlit, so EC2 loses most of its head start. Automatic rollback is now required, and only ECS has it built in.

**When to pick something else:**

| If this matters most | Choose |
|---|---|
| Keeping it online for months | Option 1 |
| The lowest bill | Option 1 |
| The fewest changes to the Python code | Option 3 |

Moving from ECS to serverless later is realistic. The checks, the React page, the DynamoDB storage and the documents bucket carry over. The upload, the worker and the Terraform would change.

## Each AWS service in one sentence

| Service | What it does | Used in |
|---|---|---|
| **ECR** | Stores our Docker images. | All |
| **Parameter Store** | Keeps settings and secrets, such as the API key, encrypted. | All |
| **IAM** | Decides who and what may use each AWS resource. | All |
| **CloudWatch** | Collects logs and raises alarms. | All |
| **S3** | Stores files. | All, for Terraform state; Options 1 and 2 for documents; Option 1 also for the page |
| **CloudFront** | Gives the site a public HTTPS address and passes requests on. | 1, 2 |
| **DynamoDB** | A database with no server to run, paid for by use. | 1, 2 |
| **Lambda** | Runs code only when something happens, and charges only for that time. | 1 |
| **API Gateway** | Receives web requests and hands them to Lambda. | 1 |
| **ECS** | Starts containers, keeps them running and replaces them during a release. | 2 |
| **Fargate** | Provides the computing power for ECS containers, with no server to manage. | 2 |
| **ECS Express Mode** | A shortcut that sets up ECS, a load balancer and HTTPS for you. | 2, not chosen |
| **Application Load Balancer** | Passes requests to healthy containers only. | 2 |
| **VPC** | A private network for our resources. | 2, 3 |
| **EC2** | Rents a virtual server. | 3 |
| **EBS** | The server's encrypted disk. Holds SQLite and the documents folder. | 3 |
| **Systems Manager** | Runs commands on the server without opening it to remote logins. | 3 |

## The same for every option

### How long documents are kept

The app keeps the uploaded document for about 24 hours, so the user can undo fixes and download a corrected copy. After that, the document and the text quoted from it are deleted.

| | Options 1 and 2 | Option 3 |
|---|---|---|
| Where | A private, encrypted S3 bucket with versioning off | A folder on the server's encrypted disk |
| Deleted on request | "Delete now" removes the document and the quoted text | Not included |
| Deleted automatically | One-day S3 rule, and a 24-hour expiry in DynamoDB | Daily clean-up job |
| What stays for 30 days | Status, counts and decisions, without quoted text | The same |

**"About 24 hours" needs care.** S3 rounds one day up to the next midnight UTC, so a file can last up to about 48 hours. The daily job in Option 3 has the same effect. DynamoDB can take a few days to remove expired items. So the app itself must refuse anything older than 24 hours, whatever is still stored. If exact deletion is ever required, the app has to do it on a schedule.

### Code changes every option needs

Based on `ai-document-qa-workflow` at commit `c8a4f02`. FastAPI, LangGraph, the five rule checks, the three AI checks, the prompts and the guardrails are kept. No new checks are added.

| Today | Problem | Change |
|---|---|---|
| Streamlit screen (`app/review_app.py`) | Being replaced | New React and TypeScript page: upload, progress, report, review queue |
| `POST /check` waits for the whole check | A long check outlasts the web request | Answer at once with a run ID, check in the background, let the page ask for the result |
| A run is saved only when it finishes | The page can't show progress | Add `checking` and `failed` states, plus `waiting` in Option 1. Mark a run stuck for ten minutes as `failed`, so the user can try again |
| `run_logging.py` runs the check and saves it | Mixes logic and storage, against `AGENTS.md` | Split them |
| Run logs go to a file in the project folder | The file is lost with the container | Write them to standard output, which AWS collects. Leave out the file name |
| A missing API key quietly gives a rules-only report | A broken release looks healthy | Refuse to start without the key. In Option 1 this applies to the worker only, because the API can't read the key |
| `/health` always answers `ok` | Rollback depends on this answer | Report unhealthy when set-up is wrong, and include the release version. Don't call Anthropic from it |
| The upload is deleted when the check ends | Nothing is left to correct or download | Keep it for about 24 hours, as described above |
| Nothing applies a fix. `suggested_fix` is a sentence such as "use one name throughout", not replacement text | Undo and a corrected copy need an exact change to make | New feature: apply, undo and build a corrected `.docx`. It needs its own spec |
| Findings, with their quotes and paragraph text, are kept for good | Quoted text would outlive the document | Store them so they can be deleted with the document, apart from the run's counts and decisions |
| No limit on the total time of a check | 30 AI calls of 60 seconds could take half an hour | Add an overall limit and return a partial report |
| The size limit covers only the zipped file | A small `.docx` can unpack to something huge | Limit the unpacked size too |
| Anyone can use the API | Strangers could spend the API credit | Add the shared access code described below |
| Settings and prompts are found relative to the source folder | Breaks if installed as a package | Copy the project folder into the image with the same layout |
| One requirements file, with Streamlit and test tools | Large image | Drop Streamlit, separate the development tools |
| No Dockerfile | Needed for ECR | One image: build React with Node, then copy it into the Python image. Option 1 also uploads the built page to S3 |

**Long documents need testing.** Each AI check has at most 8 turns and reads up to 60 paragraphs at a time, so it can run out on documents of more than about 420 paragraphs. Text in tables, headers, footers and footnotes isn't checked today.

### Pipeline

In all three options, GitHub Actions runs the pipeline and Terraform defines the AWS resources. Nobody deploys by hand. Each diagram shows this as steps D1, D2 and so on.

| When | Steps |
|---|---|
| Pull request into `develop` | Lint, tests, image build, `terraform plan` |
| Merge to `develop` | Lint, tests, image build, push to ECR tagged with the commit, `terraform apply`, check the live address |

- GitHub signs in to AWS with OIDC, so there are no stored AWS keys. Sign-in already works, but the role has no permissions yet.
- `terraform plan` on pull requests needs a second, read-only role, as noted in [decision 0001](../decisions/0001-sign-in-to-aws-with-oidc.md).
- Terraform state goes in its own private, encrypted S3 bucket with versioning and locking. It is never the bucket that holds documents.
- If a release fails: ECS goes back by itself in Option 2, the alias stays on the old version in Option 1, and the deploy script restarts the previous image in Option 3.
- The state bucket and the ECR repository come first, from a small separate Terraform folder, because the application can't be released until an image exists.
- The last step compares the version reported by `/health` with the commit just released. This proves which version is live, whatever Terraform says.

### Who can get in

**Chosen: one shared access code**, stored in Parameter Store and checked by FastAPI. Without it, anyone who finds the address could spend the Anthropic credit.

- It is quick to build and easy to hand out.
- Its limits: everyone with the code sees every run, and reviewers type their own name. That is fine for made-up test documents.
- **Not chosen: Cognito**, AWS's sign-in service. Each person gets an account and sees only their own runs. It is the better choice for real users, but it is noticeably more work.

Also set a monthly spend limit in the Anthropic workspace, a daily limit on checks, and an AWS budget alert.

### Documents leave the UK

The document text is sent to Anthropic, which currently offers only "global" or "US" processing and deletes API data within 30 days by default. Deleting a document in our app, even with "Delete now", does not delete Anthropic's copy. That is fine for made-up test documents. Get approval before using real ones.

### After the demo

**Chosen: switch everything off when the demo is finished.** Run `terraform destroy`, which also deletes any documents still kept, then remove the state bucket and the ECR repository, and check the AWS billing page. With Options 2 and 3, forgetting this costs $20 to $41 a month.

## What was ruled out

| Idea | Reason |
|---|---|
| App Runner | Closed to new customers; AWS points to ECS Express Mode instead |
| ECS Gateway | Terraform doesn't support it yet |
| Kubernetes (EKS) | Far too much to run for one small application |
| SQLite on a shared network disk with ECS | Two containers run at once during a release, and SQLite isn't safe to share that way |
| A private network with a NAT gateway | Another hourly charge, only to let the container reach Anthropic |

## What has not been checked

- Nothing here has been built or run on AWS. The rollback behaviour comes from AWS's documentation and the Terraform provider's source code.
- 60 seconds per document and 0.5 vCPU with 1 GB for the container are guesses. Measure them.
- Lambda's start-up delay and the image size are unknown until the image exists.
- The deletion times come from AWS's documentation. Test that "Delete now" and the automatic deletion really remove the document and the quoted text.
- Costs leave out tax, unusual traffic and anything else in the AWS account.

## Decisions

| Question | Decision | Status |
|---|---|---|
| Hosting | Standard ECS on Fargate | **Proposed, awaiting approval** |
| Uploaded documents | Keep for about 24 hours, then delete with the quoted text | Chosen by the owner |
| Who can get in | One shared access code | Chosen by the owner |
| After the demo | Switch it off | Chosen by the owner |
| Web address | The `cloudfront.net` address, no domain | Chosen by the owner |

The other choices also fit Option 1. Option 3 can't use a `cloudfront.net` address as designed, so the web address would need another look. Once the hosting is approved, record the choice in [`docs/decisions/`](../decisions/README.md).

## Sources

- ECS: [Express Mode resources](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html), [Express Mode releases and rollback](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-update-full.html), [circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html), [deregistered task definitions](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deregister-task-definition-v2.html), [ECS Gateway](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/gateway-overview.html)
- Terraform: [`aws_ecs_express_gateway_service`](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecs_express_gateway_service), [`aws_ecs_service`](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecs_service), [`aws_cloudfront_vpc_origin`](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudfront_vpc_origin)
- Deletion: [S3 expiry timing](https://repost.aws/knowledge-center/s3-lifecycle-rule-delay), [DynamoDB expiry](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html), [S3 events and loops](https://docs.aws.amazon.com/lambda/latest/dg/with-s3.html)
- HTTPS: [CloudFront private origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html), [AWS certificates need a domain you control](https://docs.aws.amazon.com/acm/latest/userguide/acm-public-certificates.html), [Let's Encrypt certificates for IP addresses](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability)
- Lambda: [limits](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html), [retries](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html), [aliases](https://docs.aws.amazon.com/lambda/latest/dg/configuration-aliases.html), [API Gateway limits](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html)
- Prices: [AWS public price list](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html), [CloudFront](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/)
- Anthropic: [data residency](https://platform.claude.com/docs/en/manage-claude/data-residency), [data retention](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)
