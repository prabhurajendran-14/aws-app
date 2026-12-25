# 0001: GitHub signs in to AWS with OIDC, not access keys

Status: Accepted
Date: 2026-12-25

## Why this came up

The deploy pipeline runs on GitHub and needs permission to change things in AWS.

## What we chose

GitHub gives each workflow run a short-lived identity token. AWS checks it and lets the run use one IAM role. The role accepts only this repository's `development` environment, and that environment accepts only the `develop` branch.

## Other options

- **An access key saved as a GitHub secret.** Quicker to set up, but it works until someone removes it, so a leak is serious.

## What it costs us

- A one-off setup in both AWS and GitHub.
- The role's trust rule includes GitHub's numeric IDs for the owner and repository. Moving to another repository means updating it.
- Pull requests cannot use this role. Running `terraform plan` on them needs a second, read-only role.
