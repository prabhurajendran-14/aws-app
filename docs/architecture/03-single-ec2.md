# Option 3: One small server (EC2 with Docker Compose)

**In one sentence:** rent one small Linux server and run the existing Streamlit app on it almost as it is.

Shared parts (the changes to the checker, the non-breaking space check, the pipeline, cost assumptions) are in [comparison.md](comparison.md).

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    COG["Cognito<br/>sign-in"]
    DNS["Route 53<br/>your domain"]
    subgraph EC2["EC2 t4g.small, always running"]
        CAD["Caddy<br/>HTTPS certificate"]
        ST["Streamlit app<br/>and the checker"]
        DB[("SQLite<br/>on a separate encrypted disk")]
    end
    SNAP[("Daily disk snapshots")]
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>one Docker image"]
    GH["GitHub Actions"]

    U -- "find address" --> DNS
    U -- "1 HTTPS" --> CAD --> ST
    ST -- "2 sign in" --> COG
    ST -- "3 AI checks" --> ANT
    ST -- "4 save findings" --> DB
    DB -.-> SNAP
    SSM -. "key read at start-up" .-> ST
    GH -. "push image" .-> ECR
    GH -. "restart through Systems Manager" .-> EC2
    ECR -. "pull image" .-> ST
```

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Frontend | The existing Streamlit app | Upload, report, review queue and metrics already work |
| Sign-in | Cognito through Streamlit's built-in login | Little new code |
| Backend | Python 3.13; the checker runs inside Streamlit | No separate API needed |
| Web server | Caddy | Gets and renews the HTTPS certificate automatically |
| Storage | SQLite on its own encrypted disk, with daily snapshots | The existing storage code stays |
| Image | One arm64 image in ECR, plus the public Caddy image | |

This option **needs a domain name**, because the certificate is issued for one. Options 1 and 2 come with an HTTPS address from AWS.

## How a request flows

1. The user opens the site. Caddy handles HTTPS and passes the request to Streamlit.
2. Streamlit sends the user to Cognito to sign in.
3. The user uploads a document. It is written to a temporary folder, checked, and deleted immediately.
4. The findings are saved in SQLite.
5. The page waits with a spinner, then shows the report.

There is no queue and no "is it ready?" loop. Streamlit keeps a connection open, so it can simply wait. If the server restarts during a check, the check is lost and the user uploads again.

## Estimated monthly cost

Running all day, every day (730 hours).

| Item | Cost |
|---|---:|
| EC2 t4g.small (2 vCPU, 2 GB) | $13.72 |
| Public IPv4 address | $3.65 |
| 20 GB disk and snapshots | $2.12 |
| Domain (about $12 a year) and DNS zone | $1.50 |
| ECR, logs and alarms | $0.45 |
| **AWS total** | **about $21** |

Running it only in working hours (about 220 hours a month) brings this to roughly $12. A t4g.micro would save about $7, but 1 GB is tight for Streamlit, pandas and LangGraph together. Anthropic usage is extra.

## Security

**Documents**
- **Fewest copies of any option:** the upload exists only in a temporary folder during the check and never goes to S3.
- Findings sit in SQLite on an encrypted disk. SQLite has no automatic expiry, so a daily clean-up job must delete runs older than 30 days. Snapshots need their own expiry, or deleted findings live on in them.
- The existing app shows **every run to every user**. An owner must be added to each run and checked in every query.
- Only ports 80 and 443 are open. There is no SSH; admin access goes through AWS Systems Manager.

**Anthropic API key**
- Stored encrypted in Parameter Store, set once by hand, and read at start-up through the server's role. It is never in Git, GitHub, Terraform state or the image, and must not be written to the server's disk.
- **Weakest separation of the three:** the web page, the file parser, the database and the key share one machine. Anyone who takes over the server gets all of them.

**Limits on abuse:** at most two checks at once, enforced in our code, plus the Anthropic workspace spend limit.

## Pros

- The least new code by a wide margin. The Streamlit app, review queue, metrics page and SQLite all stay.
- Easy to picture and debug: one machine, one set of logs.
- No time limit on a check and no start-up delay.
- Predictable bill.

## Cons

- You look after a server: security updates, disk space, certificates and backups.
- If it stops, everything stops. Each deployment causes a short outage.
- It can't grow beyond one machine without replacing SQLite.
- Streamlit limits how the report can look and behave.
- It shows less AWS design than the other two, which matters if this is a portfolio project.

## How hard is it to build?

**Low.** It is the quickest route to something usable. The effort moves to later, in looking after the server.
