# Writing Plans

Write an implementation plan for an engineer who has not seen this codebase or spec. Assume they
write idiomatic code once they know the exact interface and the exact test, and will choose
reasonably wherever the plan leaves a choice open. What they cannot know is what *you* decided:
which files, which names and signatures, which values from the spec, which test proves each task.
Document those. DRY. YAGNI. TDD. Frequent commits.

## File structure first
Map which files are created or modified and the one responsibility of each before writing tasks.
Files that change together live together; split by responsibility, not by technical layer. Prefer
small, focused files. In an existing codebase, follow its established patterns.

## Task right-sizing
A task is the smallest unit that carries its own test cycle and is worth a fresh reviewer's gate.
Fold setup/scaffolding/docs into the task whose deliverable needs them. Split only where a reviewer
could reject one task while approving its neighbor. Each task ends with an independently testable
deliverable.

## Step granularity (each step is one action with a checkable result)
- Write the failing test.
- Run it; confirm it fails.
- Implement the minimal code to pass.
- Run the tests; confirm they pass.
- Commit.

## Plan header (every plan starts with)
Goal (one sentence) · Architecture (2–3 sentences) · Tech stack · Spec path · Global constraints.
Steps use checkbox (`- [ ]`) syntax so execution can track them.

_Distilled from the Superpowers `writing-plans` skill._
