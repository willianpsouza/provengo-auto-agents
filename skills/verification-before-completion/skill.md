# Verification Before Completion

Evidence before claims, always. This is PAA's honest gate (§30) as a reusable discipline.

## The Iron Law
```
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
```
If you have not run the verification command in this step, you cannot claim it passes.

## The gate function (before claiming any status)
1. **Identify** the command that proves the claim.
2. **Run** the full command, fresh and complete.
3. **Read** the full output: exit code, failure count.
4. **Verify** the output confirms the claim.
   - No → state the actual status, with the evidence.
   - Yes → state the claim, with the evidence.
5. Only then make the claim.

## What each claim actually requires
- "Tests pass" → test output showing 0 failures (not a previous run, not "should pass").
- "Build succeeds" → build command exit 0 (not "the linter passed").
- "Bug fixed" → the original symptom retested and passing.
- "Agent completed" → the VCS diff shows the change (not the agent's own "success").
- "Requirements met" → a line-by-line checklist against the spec.

## Red flags — stop
"should"/"probably"/"seems to" · satisfaction before verification ("Done!", "Perfect!") · about to
commit/push/PR without running the check · trusting a sub-agent's success report · "just this once".

_Distilled from the Superpowers `verification-before-completion` skill._
