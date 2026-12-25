# Option 3: One small server (EC2)

**Status: alternative, not proposed.** Kept for comparison with [Option 2](02-ecs-fargate.md).

**In one sentence:** rent one small Linux server and run the container on it, with the results in the existing SQLite database.

Shared parts (services explained, code changes, pipeline, visitor access) are in [comparison.md](comparison.md).

The first draft kept Streamlit, which made this option much less work than the others. With React replacing Streamlit, its remaining head start is that SQLite can stay.

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    subgraph EC2["EC2 server, always running"]
        CAD["Caddy<br/>HTTPS certificate"]
        APP["FastAPI container<br/>React page, API and checks"]
        DB[("SQLite<br/>on the server's encrypted disk")]
    end
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>Docker images"]
    GH["GitHub Actions"]

    U -- "1 open page, upload" --> CAD --> APP
    APP -- "2 AI checks" --> ANT
    APP -- "3 save findings" --> DB
    SSM -. "key, at start-up" .-> APP
    GH -. "push image" .-> ECR
    ECR -. "pull image" .-> APP
    GH -. "run the deploy script through Systems Manager" .-> EC2
```

## How a request flows

1. The user opens the address and enters the access code. Caddy handles HTTPS and passes the request to FastAPI, which serves the React page.
2. The user uploads a Word document. FastAPI keeps it in a temporary folder, saves a run marked `checking` and answers with a run ID.
3. A background thread runs the existing LangGraph workflow.
4. It saves the findings in SQLite and deletes the document.
5. The page asks "is it ready?" every two seconds, then shows the report with Accept and Reject buttons.

If the server or container stops during a check, the check is lost and the user tries again.

## Where results are stored

In **SQLite**, in one file on the server's encrypted disk, outside the container. Releases don't touch it.

- If the server is replaced, the file goes with it unless it is on a separate disk or has a snapshot. For a two-week demo with made-up documents, that may be acceptable.
- SQLite has no automatic expiry, so old findings need a clean-up job if the server stays longer.
- The Word document is never stored.

## How the API key is protected

- It is stored encrypted in Parameter Store. The owner types it in once, so it is never in Git, GitHub, the image or Terraform state.
- The deploy script reads it through the server's role and passes it to the container. It must not be written to the server's disk.
- **The weakest protection of the three:** the web page, the file reader, the database and the key share one machine. Anyone who takes over the server gets all of them.

## How it gets HTTPS

Caddy, a small web server, gets and renews a free certificate from Let's Encrypt.

- **With a domain** (about $12 a year): a normal address and a well-tested setup.
- **Without one:** Let's Encrypt now issues certificates for a bare IP address. The address would look like `https://203.0.113.10`, and the certificate lasts about six days, so renewal has to work. I have not tested this with Caddy.

## Deployment and rollback

Terraform creates the server. It does not release new versions to it, so a script does:

1. GitHub Actions pushes the image to ECR and asks Systems Manager to run the script on the server.
2. The script pulls the new image, stops the old container and starts the new one.
3. It checks `/health` for up to a minute. If that fails, it starts the previous image again and reports failure.

**The rollback is our own code.** It is short, but we have to write it, test it and trust it. Each release causes a brief outage. If the server itself breaks, nothing replaces it.

## Which code must change

On top of the [changes every option needs](comparison.md#code-changes-every-option-needs):

| File today | Change | Size |
|---|---|---|
| `storage.py` | Keep it | None |
| `config.py` | None: `DOCQA_DB_PATH` can already point at the server's disk | None |
| New deploy script | Release, health check and rollback | Medium |
| New server set-up | Install Docker, Caddy and security updates | Medium |

The parser, rules, prompts, guardrails and LangGraph workflow stay as they are.

## Estimated cost

One t4g.small (2 vCPU, 2 GB), always on.

| Item | 2 weeks | 1 month |
|---|---:|---:|
| Server | $6.32 | $13.72 |
| Public IP address | $1.68 | $3.65 |
| 20 GB disk | $0.85 | $1.86 |
| ECR and logs | $0.13 | $0.25 |
| **AWS total** | **about $9** | **about $20** |

A domain, if you want one, is extra. The cost is the same with no visitors.

## Pros

- The fewest application code changes, because SQLite stays.
- Easy to picture: one machine, one set of logs.
- About half the price of ECS.

## Cons

- The rollback is a script we own, not something AWS does.
- You look after a server: updates, disk space and certificates.
- Terraform describes only part of the system. The script does the rest.
- Every release causes a short outage.
- Weakest protection for the API key.
- It shows the least AWS design, which matters if this is a portfolio project.

## How hard is it to build?

**Low to medium.** The application work is the smallest, but the server set-up and the deploy script are extra work the other options don't have.
