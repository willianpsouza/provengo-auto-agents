# Systematic Debugging

Always find the root cause before attempting fixes. A fix that addresses the symptom without the
cause is a failure, even when the symptom disappears.

## The Iron Law
```
NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST
```
Use this *especially* under time pressure, when "just one quick fix" seems obvious, or when a
previous fix did not work. Simple bugs have root causes too.

## The four phases (complete each before the next)
1. **Investigate root cause.** Read the error and full stack trace — they often name the fix.
   Reproduce consistently (exact steps; every time?). Check recent changes (git diff, new deps,
   config). In multi-component systems, gather evidence at each boundary; do not guess which side.
2. **Hypothesize.** State the specific mechanism you believe causes it, and what evidence would
   confirm or refute it. One hypothesis at a time.
3. **Test the hypothesis.** The cheapest experiment that confirms or kills it. If refuted, return
   to Phase 1 — do not patch a hypothesis you just disproved.
4. **Fix the cause, then verify.** Change the root cause, then reproduce the original symptom and
   confirm it is gone (hand off to verification-before-completion).

## Red flags
Changing code before you can explain the mechanism · trying multiple fixes hoping one sticks ·
"it works now" without knowing why it broke.

_Distilled from the Superpowers `systematic-debugging` skill._
