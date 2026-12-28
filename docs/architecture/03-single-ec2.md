# Option 3: One small server (EC2)

**Status: alternative, not chosen.** Kept for comparison with [Option 2](02-ecs-fargate.md), which was approved.

**In one sentence:** rent one small Linux server and run the container on it, with the results in the existing SQLite database and the documents in a folder on its disk.

Shared parts (services explained, code changes, pipeline, visitor access) are in [comparison.md](comparison.md).

The first draft kept Streamlit, which made this option much less work than the others. With React replacing Streamlit, its remaining head start is that SQLite can stay.

## Diagram

![Option 3: GitHub Actions and Terraform deploy one container on an EC2 server](diagrams/03-single-ec2.png)

[Editable draw.io file](diagrams/03-single-ec2.drawio). Badges 1 to 7 are the request flow below. Badges D1 to D11 are the [deployment](#deployment-and-rollback). CloudWatch is drawn for logs only. Its alarms, and the IAM roles the running application uses, are not drawn.

## How a request flows

1. The user opens the address and enters the access code. Caddy handles HTTPS and passes the request to FastAPI, which serves the React page.
2. The user picks a document type and a font, and uploads a Word document. FastAPI keeps it in a folder on the server's encrypted disk, saves a run marked `checking` and answers with a run ID.
3. A background thread runs the existing LangGraph workflow.
4. It saves the findings in SQLite. The document stays in the folder.
5. The page asks "is it ready?" every two seconds, then shows the document with its findings highlighted. The user accepts or rejects fixes, types a replacement, marks the other findings, and can undo any of it.
6. For a download, FastAPI builds the corrected copy from the original and the accepted changes, checks it, and sends it straight to the browser. If a safety check fails, there is no file and the page says why. The copy is not stored.
7. "Delete document" removes the document, the quotes, the typed text and the file name at once. Otherwise a daily clean-up does the same for everything older than 24 hours.

If the server or container stops during a check, the check is lost and the user tries again. The document is still in the folder, so they don't have to upload it a second time.

## Where results are stored

Results are in **SQLite**, in one file on the server's encrypted disk, outside the container. Releases don't touch it.

The Word document is in **a folder on the same encrypted disk**, also outside the container. It is kept for about 24 hours, so the user can undo fixes and download a corrected copy.

- **The original is never changed.** The app saves each decision and builds the corrected copy from the original every time, so an undo only leaves a change out.
- **"Delete document"** deletes the document, the quotes, the typed text and the file name straight away.
- **Daily clean-up:** a scheduled job on the server does the same for documents older than 24 hours. In SQLite, it clears the quotes, the typed text and the file name. It runs once a day, so a file can last up to about 48 hours. The app must refuse to show or download anything older than 24 hours.
- **We own the clean-up.** If the job stops working, documents pile up without anyone noticing, so it needs a test and a log message in CloudWatch.
- **Cleared text can stay in the SQLite file** until something overwrites it. Turning on SQLite's `secure_delete` setting overwrites it at once.
- **Kept for 30 days:** the run's status, counts and decisions, meaning which check, what was decided, by whom and when. No quotes, typed text or file name. The same job then removes them.
- If the server is replaced, the results and documents go with it unless they are on a separate disk or have a snapshot. A snapshot would also keep copies of documents after the clean-up. For a two-week demo with made-up documents, losing them may be acceptable.

## Who may do what

| Who | May |
|---|---|
| The server's role | Pull the image, read the key and the access code, take commands from Systems Manager, write logs |
| The application container | Open the documents folder and the SQLite file, and nothing else on the disk |

No S3 permission is needed for documents, because they never leave the server's disk except to be checked or downloaded.

## How the API key is protected

- It is stored encrypted in Parameter Store. The owner types it in once, so it is never in Git, GitHub, the image or Terraform state.
- The deploy script reads it through the server's role and passes it to the container. It must not be written to the server's disk.
- **The weakest protection of the three:** the web page, the file reader, the database, the kept documents and the key share one machine. Anyone who takes over the server gets all of them.

## How it gets HTTPS

Caddy, a small web server, gets and renews a free certificate from Let's Encrypt.

- **With a domain** (about $12 a year): a normal address and a well-tested setup.
- **Without one:** Let's Encrypt now issues certificates for a bare IP address. The address would look like `https://203.0.113.10`, and the certificate lasts about six days, so renewal has to work. I have not tested this with Caddy.

## Deployment and rollback

GitHub Actions runs the pipeline. The steps every option shares (D1 to D6) are in [comparison.md](comparison.md#pipeline). Terraform creates and updates the server, its network and its permissions (D7). It does not release new versions of the application, so a script does:

1. GitHub Actions asks Systems Manager to run the script on the server (D8).
2. The script pulls the new image from ECR, reads the key, stops the old container and starts the new one (D9).
3. It checks `/health` for up to a minute. If that fails, it starts the previous image again and reports failure (D10).
4. The pipeline checks the live address (D11).

**The rollback is our own code.** It is short, but we have to write it, test it and trust it. Each release causes a brief outage. If the server itself breaks, nothing replaces it.

## Which code must change

Reviewing, undo, typed replacements and the corrected download already work, in `review/` and the API, with a folder and SQLite. This option keeps both. On top of the [changes every option needs](comparison.md#code-changes-every-option-needs):

| File today | Change | Size |
|---|---|---|
| `storage.py` | Keep SQLite. Clear the quotes, typed text and file name of one run, and turn on `secure_delete` | Small |
| `review/stores.py` | Keep the folder, which already holds each original under its run ID. Add a delete | Small |
| New daily job | Call the same delete for runs older than 24 hours, and remove what is left after 30 days | Small |
| `config.py` | None: `DOCQA_DB_PATH` can already point at the server's disk, and the documents folder sits next to the database | None |
| New deploy script | Release, health check and rollback | Medium |
| New server set-up | Install Docker, Caddy and security updates | Medium |

The parser, rules, prompts, guardrails, LangGraph workflow and review logic stay as they are.

## Estimated cost

One t4g.small (2 vCPU, 2 GB), always on.

| Item | 2 weeks | 1 month |
|---|---:|---:|
| Server | $6.32 | $13.72 |
| Public IP address | $1.68 | $3.65 |
| 20 GB disk | $0.85 | $1.86 |
| ECR and logs | $0.13 | $0.25 |
| **AWS total** | **about $9** | **about $20** |

Kept documents fit on the 20 GB disk, so they add nothing: 200 documents of 10 MB in one day would take 2 GB. A domain, if you want one, is extra. The cost is the same with no visitors.

## Pros

- The fewest application code changes, because SQLite and the documents folder stay.
- Easy to picture: one machine, one set of logs.
- About half the price of ECS.

## Cons

- The rollback is a script we own, not something AWS does.
- You look after a server: updates, disk space, certificates and the daily clean-up.
- Terraform describes only part of the system. The script does the rest.
- Every release causes a short outage.
- Weakest protection for the API key.
- It shows the least AWS design, which matters if this is a portfolio project.

## How hard is it to build?

**Low to medium.** The application work is the smallest, but the server set-up and the deploy script are extra work the other options don't have.
