# Option 2: One container on ECS Fargate

**Status: proposed, awaiting approval.** This means standard ECS, not Express Mode.

**In one sentence:** one container holds the React page, the API and the checks, AWS keeps it running, and a failed release is replaced by the previous one automatically.

The reasons for choosing it are in [comparison.md](comparison.md). Shared parts (services explained, code changes, pipeline, visitor access) are there too.

## Express Mode or standard ECS?

Both run the same container on Fargate. The difference is who sets up what is around it. Express Mode creates the load balancer, certificate, scaling and alarms for you. With standard ECS, we describe each one in Terraform.

| | ECS Express Mode | Standard ECS |
|---|---|---|
| Terraform support | Yes, `aws_ecs_express_gateway_service`. New, with open bugs (below) | Yes, `aws_ecs_service`. Long established |
| Terraform to write | Little: one main resource and the roles | More: network, load balancer, CloudFront, service and roles |
| What Terraform can see | The service. Not the load balancer, certificate or alarms AWS makes | Every resource |
| HTTPS address | Automatic, `https://<name>.ecs.eu-west-2.on.aws` | CloudFront address (chosen), or your own domain |
| **What triggers a rollback** | More than 1% of requests failing, twice within 3 minutes | The new container failing to start or failing health checks, 3 times |
| Can we change that rule in Terraform? | No | The number of failures is fixed, but we can add our own alarms |
| Length of a release | At least 6 minutes of built-in waiting | A few minutes |
| Time to finish a running check before shutdown | 30 seconds | Up to 120 seconds |
| **AWS cost, 2 weeks** | **about $22** | **about $19** |
| **AWS cost, 1 month** | **about $48** | **about $41** |

**Choose standard ECS.** Express Mode is quicker to set up, but its rollback does not suit a quiet demo:

- It watches the error rate of live traffic. With almost no visitors there is little to measure, so a faulty release may not be noticed.
- It counts "bad request" errors (4xx) as well as server errors. In a quiet period, one visitor typing the wrong access code is far more than 1% of traffic, so a good release could be rolled back.
- AWS's documentation does not say clearly what Express Mode does when the new container never starts. That is the most likely failure here.

Standard ECS tests the container itself, so it works with no visitors at all.

### Does Terraform work with both?

Yes, with different levels of trust.

- **Express Mode:** open bugs in the Terraform AWS provider include [an error after a successful apply when scaling defaults are left out](https://github.com/hashicorp/terraform-provider-aws/issues/49511) (there is a workaround) and [a failure when the cluster is changed](https://github.com/hashicorp/terraform-provider-aws/issues/47280). It also [can't yet use a custom task definition](https://github.com/hashicorp/terraform-provider-aws/issues/48747), which AWS itself supports.
- **ECS Gateway**, a newer feature, would give standard ECS an automatic HTTPS address too. Terraform [doesn't support it yet](https://github.com/hashicorp/terraform-provider-aws/pull/50677), so it is ruled out for now.

### Does rollback work with Terraform?

For standard ECS, yes, if these are set:

| Setting | Why |
|---|---|
| `deployment_circuit_breaker` with `enable` and `rollback` on | Tells ECS to go back when the new container keeps failing |
| `wait_for_steady_state = true` | Terraform waits for the result, and the pipeline turns red if ECS rolled back. Without it, the pipeline goes green too early |
| `skip_destroy = true` on the task definition | Keeps the previous version's settings. By default Terraform deregisters them, and AWS doesn't allow a service to be updated to deregistered settings |
| Keep the last 10 images in ECR | The previous image must still exist |

After a rollback the old version is live, the pipeline is red, and the faulty code is still on `develop`. Fix or revert it with a new pull request.

**What rollback does not cover:**
- The very first release, because there is nothing to go back to.
- A container that starts and looks healthy but gives wrong answers. Tests must catch that.
- Other Terraform changes in the same release, such as a changed permission. Only the container goes back.

This comes from the AWS documentation and the Terraform provider's source code. **It has not been tried.** The first task after building should be to release a deliberately broken image and watch it roll back.

## Diagram

```mermaid
flowchart LR
    U["User's browser"]
    CF["CloudFront<br/>HTTPS address"]
    subgraph VPC["VPC, London"]
        ALB["Load balancer<br/>private, no public address"]
        subgraph TASK["Fargate container, always running"]
            APP["FastAPI<br/>React page and API"]
            BG["Background check<br/>LangGraph workflow"]
        end
    end
    DB[("DynamoDB<br/>runs, findings, decisions")]
    SSM["Parameter Store<br/>Anthropic key"]
    ANT["Anthropic API"]
    ECR["ECR<br/>Docker images"]

    U -- "1 open page, upload" --> CF --> ALB --> APP
    APP -- "2 create run" --> DB
    APP -- "3 start check" --> BG
    BG -- "4 AI checks" --> ANT
    BG -- "5 save findings" --> DB
    APP -- "6 read report" --> DB
    SSM -. "key, at start-up" .-> TASK
    ECR -. "image, at start-up" .-> TASK
```

## How a request flows

1. The user opens the CloudFront address and enters the access code. FastAPI serves the React page.
2. The user uploads a Word document. FastAPI checks the size and type and keeps it in a temporary folder.
3. FastAPI saves a run marked `checking` and answers straight away with a run ID.
4. A background thread runs the existing LangGraph workflow: the rule checks and the three AI checks.
5. It saves the findings, marks the run `needs_review` or `final`, and deletes the document.
6. The page asks "is it ready?" every two seconds, then shows the report with Accept and Reject buttons.

**The weak point is step 4.** The check exists only inside this container. With `stopTimeout` set to 120 in Terraform (the default is 30), a normal release gives it up to 120 seconds to finish. Recorded checks took 4 to 8 seconds. If the container crashes, the check is lost, so the app must mark any run stuck for ten minutes as `failed` and let the user try again.

## Where results are stored

In **DynamoDB**: one table for runs, findings and review decisions.

- SQLite can't stay. A Fargate container's disk is erased whenever the container is replaced, so every release would wipe the history. During a release two containers also run side by side, each with its own file.
- The Word document is never stored. It sits in a temporary folder until the check ends.
- Findings quote the document, so they expire after 30 days. `terraform destroy` removes the table.

## How the API key is protected

- It is stored encrypted in Parameter Store. The owner types it in once, so it is never in Git, GitHub, the image or Terraform state.
- ECS reads it at start-up and passes it to the container. Only ECS's start-up role may read it; the application's own role can't.
- If the key is missing, the container can't start and the release rolls back.
- **Limit:** the same container handles public requests and holds the key in memory. Option 1 separates these.
- A new key takes effect only when the container restarts.
- The shared access code is stored and passed to the container in the same way.

## How it gets HTTPS

- CloudFront gives an address such as `https://d1234abcd.cloudfront.net`, with a certificate. **No domain is needed.**
- The load balancer has no public address. Only CloudFront can reach it, through a private link called a VPC origin.
- The container has a public address for its calls to Anthropic, but its firewall accepts incoming traffic only from the load balancer.
- Traffic between CloudFront and the container stays on AWS's private network but is not encrypted there. That is fine for made-up test documents. Before using real ones, add a domain and a certificate on the load balancer.

A load balancer can't have a trusted certificate for its own AWS address. That is why standard ECS needs either CloudFront or a domain.

## Which code must change

On top of the [changes every option needs](comparison.md#code-changes-every-option-needs):

| File today | Change | Size |
|---|---|---|
| `storage.py` | Replace the SQLite functions with DynamoDB ones | Large |
| `api.py` | On shutdown, let a running check finish | Small |
| `config.py` | None for the key: it already reads `ANTHROPIC_API_KEY` | None |

The parser, rules, prompts, guardrails and LangGraph workflow stay as they are.

## Estimated cost

One container (0.5 vCPU, 1 GB, arm64), always on.

| Item | 2 weeks | 1 month |
|---|---:|---:|
| Load balancer | $9.17 | $19.93 |
| Fargate container | $7.63 | $16.58 |
| One public IP address, so the container can reach Anthropic | $1.68 | $3.65 |
| DynamoDB, ECR, logs, alarm | $0.25 | $0.50 |
| CloudFront (within the free allowance) | $0.00 | $0.00 |
| **Standard ECS total** | **about $19** | **about $41** |
| Express Mode: two more public IP addresses | $3.36 | $7.30 |
| **Express Mode total** | **about $22** | **about $48** |

The cost is the same with no visitors. Building for x86 instead of arm64 adds about $2 for two weeks.

## Pros

- **The only option where AWS does the rollback itself.**
- Easy to explain: one image, one container, one address.
- The page and API are released together, so they can't get out of step.
- The same image runs on a laptop.
- No server to patch.

## Cons

- The most expensive option, mostly for a load balancer in front of one container.
- SQLite must be replaced.
- A check is lost if the container crashes.
- Standard ECS needs more Terraform than Express Mode.

## How hard is it to build?

**Medium.** The Terraform is longer than for Option 3, but each piece is common and well documented. The DynamoDB change is the largest piece of Python.
