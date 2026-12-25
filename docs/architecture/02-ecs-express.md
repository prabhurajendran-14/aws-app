# Option 2: One always-on container (ECS Express Mode on Fargate)

**In one sentence:** one container serves the web page, the API and the checks, and AWS runs it behind a load balancer all day.

Shared parts (the changes to the checker, the non-breaking space check, the pipeline, cost assumptions) are in [comparison.md](comparison.md).

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    COG["Cognito<br/>sign-in"]
    ALB["Application Load Balancer<br/>HTTPS address from AWS"]
    subgraph FG["Fargate task, always running"]
        APP["FastAPI<br/>web page and API"]
        BG["Background thread<br/>the checker"]
    end
    S3[("S3<br/>uploads, deleted within about a day")]
    DB[("DynamoDB<br/>runs and findings")]
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>one Docker image"]

    U -- "1 sign in" --> COG
    U -- "2 page, upload, report" --> ALB --> APP
    APP -- "3 save file" --> S3
    APP -- "4 create run" --> DB
    APP -- "5 start check" --> BG
    BG -- "6 AI checks" --> ANT
    BG -- "7 save findings" --> DB
    SSM -. "key added at start-up" .-> FG
    ECR -. "image" .-> FG
```

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Frontend | The same TypeScript page as Option 1, served by FastAPI | One address, one deployment |
| Sign-in | Cognito, invite-only; FastAPI checks the token | Same sign-in as Option 1, but our code does the check |
| Backend | Python 3.13, FastAPI and the checker in one container (0.5 vCPU, 1 GB, arm64) | Closest to how the API runs today |
| Hosting | ECS Express Mode | Creates the load balancer, certificate, HTTPS address and scaling from one Terraform resource |
| Storage | S3 for uploads, DynamoDB for runs and findings | A Fargate task's own disk is lost when it is replaced, so SQLite isn't safe here |
| Image | One image in ECR | |

**Why not App Runner?** It used to be the obvious choice for one container, but AWS has closed it to new customers and recommends ECS Express Mode.

## How a request flows

1. The user signs in through Cognito.
2. The user uploads the document. It passes through the load balancer to FastAPI.
3. FastAPI checks the token, size and file type, then saves the file to S3.
4. It saves a run marked `checking` and answers straight away with a run ID.
5. A background thread in the same container starts the check.
6. It runs the rule checks and then the three AI checks through Anthropic.
7. It saves the findings, marks the run `done` and deletes the upload.
8. The page asks "is it ready?" every two seconds, then shows the report.

**The weak point is step 5.** The job exists only in the container's memory. If the container is replaced during a deployment, that check is lost. The app must mark any run stuck for ten minutes as `failed` so the user can try again. Fixing this properly means adding a queue and a separate worker, which is most of Option 1 at a higher price.

## Estimated monthly cost

Running all day, every day (730 hours).

| Item | Cost |
|---|---:|
| Application Load Balancer | $19.93 |
| Fargate, 0.5 vCPU and 1 GB, arm64 | $16.58 |
| Public IPv4 addresses (2 for the load balancer, 1 for the task) | $10.95 |
| S3, DynamoDB, ECR, logs and alarms | $0.53 |
| **AWS total** | **about $48** |

Express Mode itself is free; you pay for what it creates. About two thirds of this bill is the load balancer and IP addresses, so a smaller container saves little. The load balancer can be shared by up to 25 Express services, which would spread the cost if there were more apps. Anthropic usage is extra.

## Security

**Documents**
- HTTPS to the load balancer, using a certificate AWS manages. The container accepts traffic only from the load balancer.
- The same storage rules as Option 1: private encrypted bucket, upload deleted after the check, one-day expiry as a backstop, findings expiring after 30 days, records separated by user, no document text in logs.
- The task has a public IP address so it can reach Anthropic without a paid NAT gateway. Its security group blocks direct access from the internet.

**Anthropic API key**
- Stored encrypted in Parameter Store and set once by hand. ECS adds it to the container at start-up. It is never in Git, GitHub, Terraform state or the image.
- **Weaker than Option 1:** the key sits in the same process that handles public requests and opens untrusted files.
- Changing the key needs a redeployment, because it is read only at start-up.

**Limits on abuse:** at most two checks at once and one container, enforced in our code, plus the Anthropic workspace spend limit.

## Pros

- Easy to explain: one container behind one HTTPS address.
- No start-up delay and no short time limit on a check.
- The same container runs on a laptop, so problems are easy to reproduce.
- A common production pattern that scales by adding containers.

## Cons

- The most expensive option, and it costs the same with no users.
- Checks in progress are lost when the container is replaced.
- One busy process does everything: a large document slows the page for everyone.
- Sign-in checks are our responsibility.
- Express Mode creates resources on our behalf, so Terraform doesn't manage each one directly.

## How hard is it to build?

**Low to medium.** There are fewer AWS parts than Option 1, but it needs the same frontend, sign-in and DynamoDB work.
