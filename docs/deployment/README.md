# Deployment

How the application gets from GitHub to AWS. Update this in the same pull request as any change to Docker, the workflows or Terraform.

## Done

| Item | Detail |
|---|---|
| Region | London, `eu-west-2` |
| GitHub environment | `development`, limited to the `develop` branch |
| AWS identity provider | GitHub Actions OIDC |
| IAM role | `github-actions-dev`, with no permissions attached yet |
| Test | A test workflow signed in successfully. It was removed, because it printed the AWS account ID in the public log |

The identity provider and the role were created by hand, because the pipeline needs them before it can run.

## Planned pipelines

| When | Steps |
|---|---|
| Pull request into `develop` | Verify, test, build, `terraform plan` |
| Merge to `develop` | Verify, test, build, push the image to ECR, `terraform apply`, check the live app |

- `terraform plan` only shows what would change. Nothing is altered until `apply`.
- Terraform keeps a record of what it has created, called state, in an S3 bucket.
- Both workflows call the same test and build files, so the checks cannot drift apart.
- If a release is unhealthy, AWS goes back to the previous one. The faulty code is still on `develop`, so it is then fixed or reverted with a new pull request.

## What the image must hold

Besides the code, `config.yaml` and the prompts, the tour's sample needs two files from `backend/`:

- `data/synthetic/dev/engagement_letter_16.docx`
- `data/replay/run_E.json`

Without them, only "Take the tour" fails.

## Settings and secrets

Names only. Never write values here.

| Name | Kept in | Used for |
|---|---|---|
| `AWS_ROLE_ARN` | GitHub environment variable | Which role the pipeline uses |
| Anthropic API key | AWS Parameter Store | LLM checks |
| Shared access code | AWS Parameter Store | Letting visitors in. The container gets it as `DOCQA_ACCESS_CODE`, with at least 16 characters ([decision 0010](../decisions/0010-access-code-and-cookie.md)) |

## Decided, not built yet

| Question | Decision |
|---|---|
| Hosting | [Standard ECS on Fargate](../architecture/02-ecs-fargate.md), approved on 26 December 2026 ([decision 0005](../decisions/0005-host-on-ecs-fargate.md)) |
| How visitors get in | [One shared access code](../architecture/comparison.md#who-can-get-in), so strangers cannot spend the API credit |
| Web address and HTTPS | The `cloudfront.net` address, no domain |

## Still to decide

- The read-only role for `terraform plan`

## Switching it off

When the demo is no longer needed, remove the resources with `terraform destroy`, then check the AWS billing page for anything left running.
