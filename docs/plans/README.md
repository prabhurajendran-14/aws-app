# Plans

One file per approved spec, with the same file name. A later build step can have its own file, such as `<slug>-step-2.md`. It says **how** the feature gets built, in steps small enough to test and commit one at a time.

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
