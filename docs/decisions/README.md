# Decisions

A short note for each choice a reviewer might question: why we made it and what it costs us. Aim for half a page.

Accepted notes are not rewritten. If we change our mind, write a new note and mark the old one as replaced.

| No. | Decision | Status |
|---|---|---|
| [0001](0001-sign-in-to-aws-with-oidc.md) | GitHub signs in to AWS with OIDC, not access keys | Accepted |
| [0002](0002-separate-repository-for-aws.md) | The AWS version has its own repository | Accepted |
| [0003](0003-new-checks-stay-out-of-the-evaluation.md) | The new checks stay out of the evaluation | Accepted |
| [0004](0004-change-text-in-place.md) | The corrected file changes text in place | Accepted |
| [0005](0005-host-on-ecs-fargate.md) | Host the app on standard ECS with Fargate | Accepted |
| [0006](0006-set-fonts-on-the-text.md) | A font fix is set on the text, not in the styles | Accepted |
| [0007](0007-page-addresses-after-the-hash.md) | Page addresses come after the # | Accepted |
| [0008](0008-tour-uses-saved-ai-answers.md) | The tour uses one sample with saved AI answers | Accepted |
| [0009](0009-keep-document-text-apart.md) | Document text is kept apart from what stays | Accepted |
| [0010](0010-access-code-and-cookie.md) | The access code is checked once, then a signed cookie | Accepted |
| [0011](0011-roles-in-the-first-folder.md) | The roles are in the first Terraform folder | Accepted |
| [0012](0012-review-check-by-check.md) | The review goes check by check, with two buttons for a finding that needs a person | Accepted |
| [0013](0013-tour-without-the-code.md) | A tour pass opens one sample document without the access code | Accepted |

## Template

```markdown
# 0000: Title

Status: Proposed, Accepted, or Replaced by 0000
Date: YYYY-MM-DD

## Why this came up

## What we chose

## Other options

## What it costs us
```
