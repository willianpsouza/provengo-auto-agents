# Practices from PromptEngineer → adopt in ProvengoAutoAgents

Source: https://github.com/willianpsouza/PromptEngineer — the methodology (53+ real steps,
production SaaS) where structured AI-assisted development started. This maps its battle-tested
practices to concrete changes that make PAA the standard AI software-development platform,
**without losing the Virtue Tree** (the flagged must-keep).

## The practices and how PAA adopts them

| Practice (PromptEngineer) | What it is | PAA adoption | Status |
|---|---|---|---|
| **Virtue Tree** | Decision-health dashboard: roots/trunk/branches/fruits, temporal weighting, per-face health, session-start risk check | New `virtue_tree` per project (JSON + DB), branch-health API + dashboard page, update on each run, risk surfaced before work | **build (priority 1)** |
| **4-file chronological memory** (`NNNN_user_prompt / claude_executions / decisions / finish`) | Institutional memory per step; `decisions.md` = most valuable | PAA already stores executions + events + artifacts. Add per-run artifacts: `decisions` (why + alternatives discarded) and `finish` (outcome, metrics, next steps) | **build (priority 2)** |
| **CLAUDE.md entry + docs/ faces + Loading Matrix** | Concise entry point; one doc per "face"; load on-demand per task type | Per-project `faces` + a loading matrix the engine uses to pick which context docs/agents a task loads (no context bloat) | **build (priority 3)** |
| **Assessment toolkit** (RepoAnalysis, RepoAnalysisDeeply, GitGems, PythonToGolang, JavaScriptFrameworks) | Read-only, evidence-based audits | Seed PAA workflows/agents from these prompts; wire into project **onboarding** (already read-only on host) and a `repo-audit` / `git-forensics` workflow | partial (onboarding exists) |
| **Evidence over opinion** | Every finding cites file/line/commit; no guesswork | Enforce in agent system prompts + require citations in onboarding/council output; grade it in the eval lab | fold into prompts |
| **Parallel AI workflow** | Numbered steps, reserved migrations/slugs, separate branches, human merges | PAA council already fans out in parallel for *analysis*; extend to parallel *builds* with step reservations + branch-per-step | future |
| **Design principles** | Zero magic, explicit SQL, flat payloads, multi-tenant, soft delete, audit-everything, faces-not-layers | Bake into `backend`/`architect` agent defaults and the pipeline's conventions | fold into agents |
| **Module checklist + 2 quality rounds** | Mandatory checklist per module; functional + integration rounds | Extend the pipeline gate from build+test to a checklist-driven, two-round gate | enhance pipeline |

## Must-keep: the Virtue Tree in PAA

The Virtue Tree is the key innovation and the one to preserve exactly. Design for PAA:

**Model** — per project (and for PAA itself, dogfooded):
- `roots` (weight 1.0, never changed), `trunk` (0.65–0.95, +0.01 per surviving step),
  `branches` (one per face; `health = Σhealthy / (Σhealthy + |Σrotten|)`),
  `healthy_fruits` (0.20+, grow with age), `rotten_fruits` (negative; TECH_DEBT/gaps),
  `fallen_leaves` (0, history only).

**Storage** — `virtue_tree` table keyed by `project_id` holding the structured JSON (same
schema as `virtue-tree.json`: `{id, decision, origin, age_steps, weight, face}`; rotten add
`severity, ref`). PAA itself gets a project row so we can track our own decision health.

**Lifecycle** — hook the update protocol into the execution lifecycle:
- session/run **start**: load the relevant branch; `>=0.85` low risk, `0.70–0.84` moderate,
  `<0.70` HIGH RISK → surface rotten fruits first;
- run **finish**: new decisions → healthy fruits; replaced → fallen leaves; resolved debts
  exit rotten; survivors gain weight and migrate fruit → trunk → root; recompute health.

**Surface** — API `GET /api/v1/projects/{id}/virtue-tree` + a dashboard panel on the project
page showing the branch-health bars:
```
BACKEND   [==================] 0.95  low risk
SECURITY  [==========........] 0.55  HIGH RISK
```

This ties directly to the Projects + onboarding feature already built: onboarding seeds the
initial branches (one per detected face); every scoped council/pipeline run updates the tree.

## Recommended order

1. **Virtue Tree** — table + API + dashboard panel + lifecycle hooks (seed from onboarding).
2. **decisions + finish artifacts** per run — the memory that feeds the tree and future runs.
3. **Loading matrix / faces** — on-demand context selection per task type.
4. Fold **evidence-over-opinion** and the **design principles** into agent prompts; extend the
   pipeline gate to a checklist + two rounds.
5. Later: parallel multi-agent **builds** with step reservations.

PAA already embodies several of these (local-first, evidence-based, human approval, isolated
workspaces, parallel council, honest gate). This plan adds the memory + decision-health spine
that made PromptEngineer repeatable — turning PAA into the standard.
