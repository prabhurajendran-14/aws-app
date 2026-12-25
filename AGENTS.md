## Engineering & Design Standards
 
### Architecture

- Keep transport/API, domain logic, and I/O/persistence strictly separated. Domain logic must not depend directly on web frameworks, CLI parsing, or raw DB/HTTP clients.

- Validate and parse external inputs at system boundaries into explicit typed models; keep internal code strongly typed.

- Avoid hidden global state and circular imports; pass dependencies explicitly.

- Optimize for clarity and local reasoning over premature abstraction. Do not introduce wrapper classes, factories, or generics without at least two concrete callers.
 
### Reliability & Errors

- Never swallow exceptions silently. Catch specific error types, attach actionable context, and let unrecoverable errors fail fast.

- Every external I/O call (HTTP, DB, subprocess, LLM/API) must have explicit timeouts and bounded retry/failure handling where appropriate.

- Never log secrets, tokens, or raw PII.
 
### Verification & Changes

- Keep diffs tightly scoped to the task; do not refactor unrelated code in the same change.

- For bug fixes, add a regression test that fails before the fix and passes after.

- Before claiming work is complete, run the project's linter, typechecker, and test suite, and verify all checks pass without adding broad ignore directives.