# Test-Driven Development (TDD)

Write the test first. Watch it fail. Write the minimal code to pass. If you did not watch the test
fail, you do not know whether it tests the right thing.

## The Iron Law
```
NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST
```
Wrote code before the test? Delete it and start over — do not keep it "as reference".

## The cycle (RED → GREEN → REFACTOR)
1. **RED** — write one small failing test for the next behavior. Run it; confirm it fails for the
   right reason (asserting real behavior, not a typo or import error).
2. **GREEN** — write the minimal code to make it pass. No more than the test demands.
3. **REFACTOR** — clean up with the test green. Re-run; still green.
4. Commit. Repeat for the next behavior.

## When to use
Always, for new features, bug fixes, refactoring, behavior changes. A bug fix starts with a test
that reproduces the bug (red), then the fix (green) — that test is the regression guard.

## Exceptions (ask first)
Throwaway prototypes, generated code, pure configuration. "Skip TDD just this once" is
rationalization — stop.

_Distilled from the Superpowers `test-driven-development` skill._
