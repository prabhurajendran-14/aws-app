# Deployment

How the application gets from GitHub to AWS. Update this in the same pull request as any change to Docker, the workflows or Terraform.

**State on 27 December 2026:** the Terraform code and the pipelines are written and checked without AWS. Nothing has been applied yet, so none of the commands below has been tried ([plan](../plans/aws-hosting.md)).

## The pipelines

| When | File | What happens |
|---|---|---|
| Pull request into `develop` | `.github/workflows/pull-request.yml` | Lint and tests, the image is built and tried, and `terraform plan` shows what a merge would change. Nothing changes on AWS |
| Merge to `develop` | `.github/workflows/deploy.yml` | The same checks, then the image is built, tried and pushed, `terraform apply` runs, and the new version is checked from outside |

- Both use `checks.yml` for lint and tests, `scripts/check-image.sh` for the image, and the last step of a release is `scripts/check-release.sh`.
- **The logs are public.** The account ID, the roles, the state bucket and the address of the app are hidden in them. Do not add a step that prints one of these in another form.
- A pull request from somebody else's copy of the repository gets no plan, because it gets no access to AWS.
- Two releases never run at once. When several wait, GitHub keeps only the newest, which holds the changes of the others.

## The parts

| Part | Who applies it | What it holds |
|---|---|---|
| Set up by hand | The owner, done | GitHub as an identity provider in AWS, the role `github-actions-dev`, and the GitHub environment `development`, limited to `develop` |
| `infra/bootstrap` | The owner, once | A bucket for Terraform's state, the image store (ECR), the roles and their permissions, and the budget email |
| Four secrets | The owner, once | The keys and the access code, in AWS Parameter Store |
| `infra/app` | The pipeline, at every merge to `develop` | Everything else: network, load balancer, CloudFront, container, documents bucket, table and logs |

- **State** is Terraform's record of what it has made. Without it, Terraform no longer knows what belongs to it.
- Everything is in London (`eu-west-2`), and its name begins with `docqa-dev`. Only CloudFront works worldwide.
- Why the roles are in the first folder: [decision 0011](../decisions/0011-roles-in-the-first-folder.md).

## Setting it up, once

The owner runs these commands on their own computer. They need Terraform 1.11 or newer, the AWS CLI and the GitHub CLI (`gh`), and must be signed in to AWS with administrator rights. Start in the main folder of the repository.

**Do not copy the output of these commands anywhere public.** Much of it shows the AWS account ID.

### 1. Find how GitHub names this repository

```bash
gh api repos/prabhurajendran-14/aws-app/actions/oidc/customization/sub --jq .sub_claim_prefix
```

- **What it does:** shows the name that GitHub puts into its sign-in tokens. Repositories made after 15 July 2026 have two numbers in it, like `repo:prabhurajendran-14@123/aws-app@456` ([GitHub](https://docs.github.com/en/actions/reference/security/oidc)). AWS compares the whole name, so it must be exact.
- **If it shows nothing,** look at the role made by hand. The part before `:environment:` is the name:

  ```bash
  aws iam get-role --role-name github-actions-dev --query "Role.AssumeRolePolicyDocument.Statement[].Condition"
  ```

- **Cost:** none. It only reads.

### 2. Find which roles AWS already has

```bash
aws iam list-roles --path-prefix /aws-service-role/ --query "Roles[].RoleName"
```

- **What it does:** lists the roles that AWS services made for themselves. Three matter here:

  | Role in the list | Line in the next step |
  |---|---|
  | `AWSServiceRoleForECS` | `ecs.amazonaws.com` |
  | `AWSServiceRoleForElasticLoadBalancing` | `elasticloadbalancing.amazonaws.com` |
  | `AWSServiceRoleForCloudFrontVPCOrigin` | `vpcorigin.cloudfront.amazonaws.com` |

- **Cost:** none. It only reads.

### 3. Fill in the settings

```bash
cp infra/bootstrap/terraform.tfvars.example infra/bootstrap/terraform.tfvars
```

Open the new file. Write the name from step 1 into `github_subject_prefix`, and remove the lines of the roles that step 2 has shown. Git ignores this file. Do not write the email address into it: Terraform asks for it.

### 4. Get Terraform ready

```bash
terraform -chdir=infra/bootstrap init
```

- **What it does:** downloads the AWS part of Terraform into the folder `.terraform`.
- **Cost:** none. **To undo:** delete that folder.

### 5. Create the first folder's resources

```bash
terraform -chdir=infra/bootstrap apply
```

- **What it does:** asks for the email address, shows what it would create, and waits for `yes`. Read the list first. It must say `0 to change, 0 to destroy`.
- **Cost:** a few cents a month, for the images and the state. The budget is free.
- **To undo:** see [Removing everything](#removing-everything).
- **Afterwards** there is a file `infra/bootstrap/terraform.tfstate`. **Keep it.** Git ignores it, because it holds the email address and the account ID. If it is lost, the app keeps running, but this folder can then only be changed or removed by hand.

It ends with three values for step 7. To see them again: `terraform -chdir=infra/bootstrap output`.

### 6. Save the four secrets

Run this once for each secret, with the name changed.

```bash
NAME=anthropic-api-key
read -rs VALUE
printf %s "$VALUE" | aws ssm put-parameter --region eu-west-2 --type SecureString --name "/docqa-dev/$NAME" --value file:///dev/stdin
unset VALUE
```

| `NAME` | What it is |
|---|---|
| `anthropic-api-key` | The key from the Anthropic Console |
| `access-code` | The code that lets visitors in: at least 16 random characters, best from a password manager |
| `langfuse-public-key` | From the Langfuse project |
| `langfuse-secret-key` | From the Langfuse project |

- **What it does:** `read -rs` waits for you to paste the value and press Enter. It shows nothing. The value goes straight to AWS, so it is neither on the screen nor in the history of the shell. AWS stores it encrypted.
- **All four must exist,** or the container does not start.
- **Cost:** none.
- **To change one:** run it again with `--overwrite`. The container reads secrets only when it starts, so it needs a new release, or: `aws ecs update-service --region eu-west-2 --cluster docqa-dev --service docqa-dev --force-new-deployment`.
- **To undo:** `aws ssm delete-parameter --region eu-west-2 --name /docqa-dev/anthropic-api-key`

To see that all four are there, without their values:

```bash
aws ssm describe-parameters --region eu-west-2 --parameter-filters "Key=Name,Option=BeginsWith,Values=/docqa-dev/" --query "Parameters[].Name"
```

### 7. Tell GitHub which roles to use

These are **secrets and not variables**, because GitHub prints variables in the log, and the log of this repository is public.

```bash
terraform -chdir=infra/bootstrap output -raw deploy_role | gh secret set AWS_ROLE_ARN --env development
terraform -chdir=infra/bootstrap output -raw plan_role | gh secret set AWS_PLAN_ROLE_ARN
terraform -chdir=infra/bootstrap output -raw state_bucket | gh secret set TF_STATE_BUCKET
```

- **What it does:** saves the three values in GitHub. The first is only for the environment `development`. The other two are for the whole repository, because a pull request does not use that environment.
- **Then remove the old variable,** which has the account ID in it: `gh variable delete AWS_ROLE_ARN --env development`. Nothing uses it any more.
- **Cost:** none. **To undo:** `gh secret delete NAME`.

### 8. Set a spend limit at Anthropic

In the Anthropic Console, set a monthly limit for the workspace of this key. It is the last safeguard if somebody gets the access code. The AWS budget does not count what the AI costs.

## The first release

Merge a pull request into `develop`. **From then on it costs about $41 a month**, also without visitors ([estimate](../architecture/02-ecs-fargate.md#estimated-cost)).

1. The pipeline builds the image, pushes it and runs `terraform apply` in `infra/app`. The first time can take half an hour, because CloudFront alone can take 15 minutes.
2. The log does not show the address of the app, because everybody can read it. This command does:

   ```bash
   aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='docqa-dev'].DomainName" --output text
   ```

3. Before anyone gets the address, do the tests in the [spec](../specs/aws-hosting.md#how-we-will-know-it-works).

**If the first release fails,** there is no earlier version to go back to. Look at why the container stopped:

```bash
aws ecs describe-services --region eu-west-2 --cluster docqa-dev --services docqa-dev --query "services[0].events[:5].message"
aws logs tail docqa-dev --region eu-west-2 --since 1h
```

| Message | What to do |
|---|---|
| `not authorized to perform` in the pipeline | A permission is missing. Add it in `infra/bootstrap`, repeat step 5, and run the pipeline again |
| `ResourceInitializationError` with `ssm` | One of the four secrets is missing or has another name. Repeat step 6 |
| `Error acquiring the state lock` | A release was stopped in the middle. If no other is running, connect to the state as in [Remove the app](#2-remove-the-app), then: `terraform -chdir=infra/app force-unlock` with the ID from the message |

To run the pipeline again, open the run on GitHub and choose **Re-run failed jobs**.

## Every later release

- The new container starts beside the old one. When it is healthy, visitors get the new one, and the old one has 120 seconds to finish a check.
- **If the new container fails three times, ECS goes back to the version before**, and the pipeline turns red. The faulty code is still on `develop`, so fix or revert it with a new pull request.
- Only the container goes back. Other changes to AWS in the same release stay.
- `terraform plan` on a pull request only shows what would change. The role for it can change nothing. It cannot take the lock on the state either, so it needs `-lock=false`.
- The pipeline cannot delete the table or the documents bucket. A change that would replace one of them fails, and the owner decides.

## Settings and secrets

Names only. Never write values here.

| Name | Kept in | Used for |
|---|---|---|
| `AWS_ROLE_ARN` | GitHub secret, environment `development` | The role for releases |
| `AWS_PLAN_ROLE_ARN` | GitHub secret, repository | The role for pull requests, which only reads |
| `TF_STATE_BUCKET` | GitHub secret, repository | Where the state is. For `terraform init -backend-config` |
| `/docqa-dev/anthropic-api-key` | AWS Parameter Store | `ANTHROPIC_API_KEY`, for the AI checks |
| `/docqa-dev/access-code` | AWS Parameter Store | `DOCQA_ACCESS_CODE`, for letting visitors in, with at least 16 characters ([decision 0010](../decisions/0010-access-code-and-cookie.md)) |
| `/docqa-dev/langfuse-public-key` | AWS Parameter Store | `LANGFUSE_PUBLIC_KEY`, for the counts, times and cost of each check |
| `/docqa-dev/langfuse-secret-key` | AWS Parameter Store | `LANGFUSE_SECRET_KEY`, for the same |
| Budget email address | Only the owner's computer and AWS | An email when the month passes $30 |

The address of Langfuse is not secret. It is the variable `langfuse_base_url` in `infra/app/variables.tf`, and it must be the region of the Langfuse account: `https://cloud.langfuse.com` for the EU, as now, or `https://us.cloud.langfuse.com` for the US.

## What the image must hold

Besides the code, `config.yaml` and the prompts, the tour's sample needs two files from `backend/`:

- `data/synthetic/dev/engagement_letter_16.docx`
- `data/replay/run_E.json`

Without them, only "Take the tour" fails.

## Checking the Terraform code

This needs no AWS account and creates nothing. Run it in `infra/bootstrap` and in `infra/app`:

```bash
terraform init -backend=false
terraform validate
terraform test
```

`terraform test` uses made-up answers instead of AWS. It compares names, keys, settings, secrets and permissions with the plan and with the Python code. It cannot show whether AWS accepts them.

## Removing everything

The owner does this by hand after the demo. **It deletes all documents and results, and cannot be undone.** Do it in this order: the second folder holds the state of the first two steps.

### 1. Stop new releases

Merge nothing into `develop` until the end. A merge would create everything again.

### 2. Remove the app

```bash
terraform -chdir=infra/app init -backend-config="bucket=$(terraform -chdir=infra/bootstrap output -raw state_bucket)"
terraform -chdir=infra/app destroy -var "image_tag=$(git rev-parse HEAD)"
```

- **What it does:** the first command connects to the state. The second shows what it would delete, and waits for `yes`. It asks for `image_tag` only because Terraform always does. Any full commit will do.
- **It can take half an hour,** mostly for CloudFront. If it stops because the network is still in use, wait five minutes and run it again: CloudFront removes its own security group and network connections a little later.
- **The cost stops here,** except for a few cents.

### 3. Remove the secrets

```bash
aws ssm delete-parameters --region eu-west-2 --names /docqa-dev/anthropic-api-key /docqa-dev/access-code /docqa-dev/langfuse-public-key /docqa-dev/langfuse-secret-key
```

Also delete the keys themselves in the Anthropic Console and in Langfuse.

### 4. Remove the images, the state bucket and the roles

Only when step 2 has finished without an error. Without the state bucket, Terraform cannot remove what is left of the app.

```bash
terraform -chdir=infra/bootstrap apply -var allow_removal=true
terraform -chdir=infra/bootstrap destroy
```

- **What it does:** the image store and the state bucket are protected while they hold something. The first command takes the protection away, and the second deletes everything in this folder. Both ask for the email address, and any address will do for the second.
- `github-actions-dev` and the identity provider stay, because they were made by hand. They cost nothing. The role has no permissions any more.

### 5. Look for anything left

```bash
aws resourcegroupstaggingapi get-resources --region eu-west-2 --tag-filters Key=Project,Values=docqa-dev --query "ResourceTagMappingList[].ResourceARN"
```

- The old task definitions may still be listed. They are only descriptions and cost nothing.
- Then remove the three GitHub secrets, and look at the AWS billing page the next day and at the end of the month.
