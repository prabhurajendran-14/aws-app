# 0005: Host the app on standard ECS with Fargate

Status: Accepted
Date: 2026-12-26

> **Note of 28 December 2026:** the app is live on AWS, and the rollback was tried with a broken release and worked ([results](../../README.md#what-was-tested-on-aws)). The text below is as it was decided.

## Why this came up

The app needs a home on AWS for a demo of about two weeks. It must run from a Docker image, be defined in Terraform, and go back to the previous version by itself when a release fails. Three options were compared. The project's AWS reviewer approved Option 2 on 26 December 2026.

## What we chose

[Option 2](../architecture/02-ecs-fargate.md): one container on standard ECS with Fargate, behind CloudFront and a private load balancer. Results go in DynamoDB and documents in a private S3 bucket.

- **AWS does the rollback.** In the other two options we would have to write and test it ourselves.
- **It is easy to explain.** One image holds the page, the API and the checks, and there is no server to patch.

## Other options

- **[Option 1, serverless on Lambda](../architecture/01-serverless-lambda.md).** About $1 a month, and it protects the API key best. It has the most parts and code changes. It is the better choice if the app stays online after the demo.
- **[Option 3, one EC2 server](../architecture/03-single-ec2.md).** About $20 a month with the fewest code changes, but we would look after a server and it protects the API key least.
- **ECS Express Mode.** Less Terraform, but its rollback watches live traffic, which does not suit a quiet demo.

The [comparison](../architecture/comparison.md) has the details.

## What it costs us

- **The highest price:** about $19 for two weeks or $41 a month, even with no visitors. It must be switched off after the demo.
- **SQLite must be replaced**, because a container's disk is erased with the container.
- **A check is lost if the container crashes.** The user starts it again, without a new upload.
- **Rollback has limits.** It cannot help the first release, catch a container that looks healthy but gives wrong answers, or undo other Terraform changes.
- **The container that faces the public also holds the API key.**
- **Traffic between CloudFront and the container is not encrypted**, though it stays on AWS's private network. Use made-up documents only until that changes.
- **Nothing has been tried on AWS yet**, including the rollback. The container size is a guess. Release a broken image on purpose as the first test.
