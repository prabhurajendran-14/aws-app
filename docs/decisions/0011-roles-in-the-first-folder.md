# 0011: The roles are in the first Terraform folder

Status: Accepted
Date: 2026-12-27

> **Note of 28 December 2026:** the app is live on AWS, and no permission was missing in the releases so far. The text below is as it was decided.

## Why this came up

The pipeline creates the app on AWS. The container needs two roles of its own, and the pipeline needs permissions. Somebody has to create those. A pipeline that can create a role can also give that role every right, and then use it. All its other limits would then mean nothing.

## What we chose

Terraform has two folders.

- **`infra/bootstrap`** is applied once by the owner, with their own rights. It holds all four roles and what they may do, the place for the state, the image store and the budget.
- **`infra/app`** is applied by the pipeline, at every merge to `develop`. It holds everything else, and no role.

So the pipeline has no right to create or change a role or a permission, not even its own. Its only right about roles is to hand ECS the two that the container uses.

The first folder keeps its state on the owner's computer. The state bucket does not exist before the first apply. The state also holds the email address of the budget alert, and in the bucket the pipeline could read it.

The deploy role itself, `github-actions-dev`, was made by hand before ([0001](0001-sign-in-to-aws-with-oidc.md)). This folder only gives it its permissions.

## Other options

- **One folder, with a permissions boundary.** AWS can limit what a new role may ever do. It works, but it is hard to explain, and a mistake in it gives the pipeline everything.
- **One folder, applied by hand.** Then there is no automatic release.
- **The first folder's state in the bucket too.** Safer against a lost computer, but it needs an extra step to move it there, and one to move it back before the bucket can be deleted.

## What it costs us

- **A new kind of resource can need two steps:** the owner first adds the permission in `infra/bootstrap`, and then the pipeline can create it. Without that the release fails with "not authorized".
- **The names are written in both folders.** A test in each compares them with the plan and the code.
- **If the owner loses the state file,** the app keeps running. But changing or removing the first folder is then work by hand.
- **Whoever can release can still reach the secrets,** by releasing an image that shows them. Only `develop` can release, and a person merges into it.
- **None of the permissions has been tried on AWS yet.** The first release may show that one is missing.
