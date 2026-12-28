# Plans

One file per approved spec, with the same file name. A later build step can have its own file, such as `<slug>-step-2.md`. It says **how** the feature gets built, in steps small enough to test and commit one at a time.

Finished plans are history and are not rewritten, so some still have open boxes. This table says where each one stands:

| Plan | State |
|---|---|
| [aws-hosting.md](aws-hosting.md) | Finished |
| [aws-storage.md](aws-storage.md) | Finished |
| [guided-tour.md](guided-tour.md), [chapters](tour-chapters.md) | Finished |
| [react-frontend.md](react-frontend.md) | Finished |
| [smart-checklist.md](smart-checklist.md), [step 2](smart-checklist-step-2.md), [step 3](smart-checklist-step-3.md) | Finished |
| [redesign.md](redesign.md) | In progress |
| [backend-audit.md](backend-audit.md) | A report from before the backend was changed, not a plan |

## Template

```markdown
# Feature name: plan

Spec: ../specs/<slug>.md

## Steps

- [ ] 1. What changes, which files, and how it is tested
- [ ] 2. ...

## Problems we hit
What went wrong, why, and how it was fixed.
```
