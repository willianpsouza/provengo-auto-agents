# Practices from PromptEngineer → adopt in ProvengoAutoAgents

Source: https://github.com/willianpsouza/PromptEngineer — the methodology (64+ real steps,
production SaaS) where structured AI-assisted development started. This maps its battle-tested
practices to concrete changes that make PAA the standard AI software-development platform,
**without losing the Virtue Tree** (the flagged must-keep). Read deeply — this is the full model,
not a skim.

---

## The methodology in one view

Four layers: **Virtue Tree** (decision health) · **5 Pillars** (quality language) · **Steps**
(chronological memory) · **Legacy onboarding**. Plus a decision spine of principles and a
continuous **judge/worker** immune system.

### Core principles (the spine)

| Principle | Rule | PAA lever |
|---|---|---|
| **Princípio Zero — health at entry** | Evaluate branch health BEFORE new work, not after. `<0.70` blocks new features until debt is treated; urgent fixes bypass but must log debt. | Run-start gate that reads the project's branch health and warns/blocks |
| **Quality = testability** | 3 laws: (1) bottom-up precedence gate `unit→regression→integration→e2e`; (2) TDD is the AI's job, human writes the spec; (3) default floor **85% coverage** when no spec. | Pipeline gate + a `test-guardian`-style agent + eval metric |
| **Resilience ∝ noves** | Declare availability target first; default **3 noves (99.9%)**. Rigor (coverage, limits, redundancy) scales with the target. Under- and over-engineering both fail. | "Declare target" field on a run/project; rigor presets per tier |
| **Economy of code — erro ≈ código²/(testes×reuso)** | Code is liability; behavior is the asset. Deleting pays quadratically. Tripod: proven reuse, minimal abstracted code, anti-over-engineering cap (Rule of Three / AHA). | Reviewer/architect agent defaults; prune guidance |
| **Operational limits** | 5 transversal limits, calibrated by tier: connection pool (bounded), timeouts (every external I/O), internal queues (bounded→backpressure), object buffers (capped), struct/object size (small, SRP). | `<stack>-guardian` checks; backend agent defaults |
| **Hermetic prompt** | Master doc `<200 lines` = hub+links; loading matrix (task type → required docs); backlog/debt are branches, prune at 10+ idle steps. | Loading matrix in the engine; per-project faces |

### Chronological memory — the 4-file law (every step)

```
.project/NNNN_user_prompt.md       — what was asked
.project/NNNN_claude_executions.md — what was done (commands, files)
.project/NNNN_decisions.md         — WHY + alternatives discarded (most valuable)
.project/NNNN_finish.md            — outcome, metrics, AND a health checklist:
                                     branch health before/after + delta,
                                     debts created, debts resolved, seeds planted
```

### Judge/worker pairs (continuous immune system)

Each discipline/stack has an **agent (judge, stack-agnostic)** that audits and a **skill
(worker, stack-specific)** that implements/fixes. Loop: **judge → point gap+severity → worker
fixes → judge re-judges.** Examples: `test-guardian`+`test-maintenance` (85% floor),
`resilience-guardian`+`resilience-maintenance` (noves tiers), `<stack>-dev`+`<stack>-guardian`
(operational-limit values per tech).

---

## Must-keep: the Virtue Tree v2.1 (canonical model to implement)

The flagged must-keep. Implement the **v2.1** model (not the simpler v1).

**9 elements:** `sementes` (seeds, weight ≈0.01 — enabling decisions; become roots or stay
seeds) · `raízes` (roots, 1.0, never changed) · `tronco` (trunk, 0.60–1.0, consolidated 10+
steps) · `galhos` (branches = faces) · `flores` (flowers 0.05 — WIP; fall if not fruit in 1
cycle) · `frutos` (fruits 0.10–0.50 — working features; the ONLY real weight) · `frutos podres`
(rotten — recent debt <10 steps, negative) · `galhos mortos` (dead branches — debt 10+ idle
steps → PODADOS.md, out of prompt) · `folhas caídas` (fallen leaves — replaced decisions, 0).

**Health formula (v2.1 — calibrated by target):**
```
peso_efetivo(fruit) = peso_base × qualidade × resiliência
    peso_base   0.10–0.50   (feature value)
    qualidade   [0,1]       (coverage vs tier floor; untested → ~0)
    resiliência [0,1]       (adherence to the availability tier)
valor_galho = Σ peso_efetivo
dreno_galho = |Σ peso_podres| + dívida_código   (dívida grows ~quadratically; over-eng counts as rotten)
saude_galho = valor_galho / (valor_galho + dreno_galho)
   valor=0 & dreno=0 → 0.50 (neutral);  no declared target → health indeterminate
```
Consequence: a feature that "works" but is untested/below its tier counts far less — health
rewards discipline, not volume.

**Seasons** (cycle length inversely proportional to size):
```
ciclo_etapas = max(5, 20 - módulos)
maturidade   = min(1.0, etapas_totais / 60)
primavera = ciclo × (1 - maturidade)   inverno = ciclo × maturidade
```
Primavera(create, high debt tolerance) · Verão(deliver, medium) · Outono(harvest, low) ·
Inverno(consolidate, zero — tests, refactor, prune, infra review).

**Phases:** Muda(0–15, grow, debt natural) · Planta(15–40, structure emerges) · Árvore(40+,
active pruning). "Plant in the right season": tests in muda, isolation in planta, prune in árvore.

**Thresholds by season** (health → action):
| health | Primavera | Verão | Outono | Inverno |
|---|---|---|---|---|
| ≥0.85 | proceed | proceed | proceed | proceed |
| 0.70–0.84 | proceed | alert | alert | resolve first |
| 0.50–0.69 | alert | block features | block features | must resolve |
| <0.50 | alert | decide | block all | block all |

**Dead-branch treatment:** PODAR (cost>benefit) · REVIVER (has plan+deadline) · ESCALAR
(affects a fruitful branch) · TRANSPLANTAR (belongs to another project) · CONGELAR (external dep).

**Evaluation cycle:** entry (season + branch health + load only relevant docs) · exit (update
fruits, record health delta in `_finish.md`, flowers→fruit or fall) · inverno (prune dead
branches, infra re-review, recompute all health, check seeds produced fruit, update
`virtue-tree.json`).

**PAA design:** `virtue_tree` per `project_id` (JSON like `virtue-tree.json`), API
`GET /projects/{id}/virtue-tree`, a dashboard panel with branch-health bars, lifecycle hooks on
run start/finish. PAA itself gets a project row (dogfood our own decision health). Onboarding
seeds the initial branches (one per detected face); every scoped council/pipeline run updates
the tree. The entry gate = Princípio Zero.

---

## The practices → PAA adoption map

| Practice | PAA adoption | Status |
|---|---|---|
| **Virtue Tree v2.1** | table + API + dashboard panel + run-start/finish hooks; seed from onboarding | **build (priority 1)** |
| **4-file memory + health checklist** | per-run artifacts `decisions` + `finish` (with branch health delta, debts, seeds) | **build (priority 2)** |
| **Hermetic prompt + loading matrix + faces** | per-project faces; engine loads only the docs/agents a task type needs | **build (priority 3)** |
| **Judge/worker pairs** | formalize PAA agents as judge (audit) + worker (fix) with a re-judge loop; start with `test-guardian`/`test-maintenance` | enhance agents |
| **Quality=testability (gate + 85% floor)** | extend pipeline gate from build+test to the bottom-up precedence gate + coverage floor | enhance pipeline |
| **Resilience ∝ noves** | "availability target" on project/run; rigor presets; resilience-guardian | fold + build |
| **Economy of code (erro≈código²)** | reviewer/architect defaults: proven reuse, minimal code, Rule of Three; prune pays quadratically | fold into agents |
| **Operational limits (5)** | `<stack>-guardian` checks; backend agent defaults (pool/timeout/queue/buffer/size) | fold + agents |
| **Assessment toolkit** (RepoAnalysis, RepoAnalysisDeeply, GitGems, PythonToGolang, JavaScriptFrameworks) | seed PAA workflows/agents; wire into onboarding + a `repo-audit`/`git-forensics` workflow | partial (onboarding exists) |
| **Legacy onboarding (End Route)** | fold its operating model into PAA onboarding for existing repos | partial |
| **Seasons / phases / pruning** | surface season + phase on the project; prune guidance at inverno | build (with tree) |
| **Evidence over opinion** | enforce file/line/commit citations in agent output; grade in eval lab | fold into prompts |
| **Parallel AI workflow** | council already fans out for analysis; extend to parallel builds with step reservations + branch-per-step | future |
| **Design principles** (zero magic, explicit SQL, flat payloads, multi-tenant, soft delete, audit-all, faces-not-layers) | backend/architect agent defaults + pipeline conventions | fold into agents |

## Recommended order

1. **Virtue Tree v2.1** — `virtue_tree` table + API + dashboard panel + run start/finish hooks; seed from onboarding; PAA itself as a tracked project.
2. **decisions + finish artifacts** per run (with the health checklist) — the memory that feeds the tree and future runs.
3. **Loading matrix / faces** — on-demand context per task type (hermetic prompt).
4. Formalize **judge/worker pairs**; extend the pipeline gate to **precedence + 85% floor**; add the **availability target (noves)** input.
5. Fold **economy-of-code**, **operational limits**, **evidence-over-opinion** and the **design principles** into agent prompts.
6. Later: parallel multi-agent **builds** with step reservations; **assessment workflows** from the toolkit.

PAA already embodies several of these (local-first, evidence-based, human approval, isolated
workspaces, parallel council, honest build+test gate, read-only host onboarding). This plan adds
the **decision-health spine + chronological memory** that made PromptEngineer repeatable —
turning PAA into the standard, with the Virtue Tree at its center.

---

## Concrete standards worth carrying over (from the deep read)

**5 Pillars** (quality language; each prevents a failure mode of speed):
P1 Tests · P2 Architecture · P3 Operation · P4 Delivery · P5 Governance. Dispute-resolver
rule: *"did this violate a pillar or only a preference?"* — moves review from taste to criterion.

**Tests (P1) — concrete defaults:** precedence gate `unit→regression→integration→e2e` is a hard
gate (refuse to climb on a holed base); parallel chains = performance + robustness. Metric floors:
unit line ≥85% / branch ≥80% / mutation ≥60% (≥70% hot-path); regression 1 test ↔ 1 bug id;
interfaces test against **real infra (container, not mock)**, ≥1 failure per edge; e2e critical-journey
100%, ≤~10% of total volume, flaky <1%, race detector mandatory on concurrent code. **F.I.R.S.T.**
= per-test property (Fast <50ms, Independent, Repeatable, Self-validating via mutation, Timely);
precedence = per-suite. **Climb height is seasonal:** Spring→unit only; Summer→+integration;
Autumn→+critical regression; Winter→e2e + mutation/race/fuzz.

**Resilience (P3/noves) — the matrix:** downtime/yr: 2n=99%≈3.65d · 3n=99.9%≈8.76h ·
4n=99.99%≈52.56min · 5n=99.999%≈5.26min. **Tier→Engineering** scales 6 dims (tests, queues/memory,
redundancy, patterns, deploy, recovery): control/data-plane split, active-active multi-region,
RTO/RPO+error-budget only at 5n. Resilience precedence gate: `timeout → retry(backoff+jitter) →
circuit breaker → fallback → redundancy → multi-region`. Both **under-** and **over-engineering**
are failures. Default 3n, must flag for confirmation. Chaos/game-days = winter activity (routine at 4–5n).

**Economy of code:** `erro ≈ código_custom² / (testes × reuso_provado)`; deleting pays
quadratically. Abstraction ceilings: **Rule of Three / AHA / WET-before-DRY**, capped by the
availability target. SDD(human writes spec) + TDD(AI derives tests→reuse+min code→refactor only
what cuts erro²)→guardian audits→human accepts vs spec.

**5 operational limits — concrete:** pool 10–25 conns/instance, `conns ≈ (cores×2)+spindles`,
Σ(instance pools) < DB `max_connections` (PgBouncer transaction-mode when many instances);
every external I/O has timeout, cascading deadlines decrease top→base, `conn max-lifetime < LB/firewall
idle timeout`; queues bounded, sized by **Little's Law `L = λ×W`**, backpressure = block / load-shed
(429); buffers reused (pools), cap on body/message/batch; functions <20 lines, small structs (SRP),
no god object. Circuit breaker example: open >50% failures in 10s, half-open after ~30s.

**Judge/worker finding format** (standardize PAA agent output): one line per finding
`<area>: <emoji> <SEV>: <problem>. <fix>.` — SEV ALTA|MÉDIA|BAIXA, emoji 🔴/🟡/🔵/✅, end with a
**veredito** + the next action for the worker; no praise, no scope creep; if healthy, say so in one
line. Guardians are read-only (Read/Grep/Glob/Bash-inspection), never fix. Cloud-SDK generation is
explicitly out of scope (flag, don't approve).

**Seasons executable:** `cycle = max(5, 20 - modules)`; `maturity = min(1, steps/60)`;
`spring = cycle×(1-maturity)` (min 1); `winter = cycle×maturity` (min 1). **Sprint Mode** = forced
spring: declare it, register ALL debt, set the following-winter deadline, never >1 cycle without a
winter. **Infra review** each winter: Light (5 items/10 min) / Full (every 3rd winter); rule:
"a stable version 2+ minors ahead → upgrade now, not in 40 steps."

**Health-at-entry bypass:** prod bugs, critical fixes and external deadlines skip the gate — but
must register the debt created.

**End Route (legacy onboarding):** find the current *system's* start, not the repo's — the oldest
point that still explains the system's form, else the first **big scar** (big rollback / rewrite /
stack migration / module split-merge / critical-infra swap). Distinguish **raiz real** (old decision
still explaining the present) from **raiz fossilizada** (sediment). Legacy gets a new "marco zero"
and almost never starts in spring (start with a winter).

**Parallel-AI protocol** (directly relevant to PAA's multi-agent core): `CLAUDE.md` read-only for
agents (only the human updates post-merge); before a parallel step, reserve its **migration number +
module slug + event namespace `{slug}:{action}`**; separate branch per step; human is the merge
orchestrator; 4 files per step; roadmap marks which phases are parallelizable; a "do NOT parallelize"
list (shared foundation, `main.go`/shared types, shared middleware, migrations touching existing tables).

**Assessment toolkit → PAA agent output contracts:** `RepoAnalysis` (8 dims, P0/Must/Should,
overall-score table) · `RepoAnalysisDeeply` (adds Privacy/Compliance + Performance; **weighted
scoring** Security 25 / Arch 15 / Quality 10 / Infra 10 / Obs 10 / Testing 10 / Frontend 5 / Docs 5 /
Privacy 5 / Perf 5; Risk Heatmap; effort S/M/L; P0 ⟂ CVSS≥7) · `GitGems` (forensic: secrets in HEAD
**and history** with exact `git log -p --all -S`, branch-exclusive files, author anomalies, backdoor
patterns; "secrets in history = COMPROMISED, rotate") · `PythonToGolang` (Green/Yellow/Red/**Black**
non-migratable tiers, ×1.5 effort rule) · `JavaScriptFrameworks` (EOL/currency, SDK <50KB gzipped).

**Self-application:** "the methodology is a branch of the tree" — review/prune it each winter; if it
doesn't beat "no methodology," it's a dead branch. (Seed weight was itself pruned from 0.50 → ≈0.)

> Reference books (links only): Clean Code, Mythical Man-Month, Measure What Matters, Release It! 2e,
> SRE/Google (free at sre.google/books), Design Patterns (GoF), Pragmatic Programmer 20th.

---

## Appendix — `virtue-tree.json` schema (v2.0.0, to implement verbatim)

Top-level: `version` "2.0.0", `generated_at`, `generated_from`, `next_step`, then objects
`growth`, `seeds`, `roots`, `trunk`, `branches`, `flowers`, `healthy_fruits`, `rotten_fruits`,
`dead_branches`, `fallen_leaves`, `scoring`, `_templates`.

```jsonc
"growth": { "phase":"seedling", "total_steps":1, "total_modules":0,
            "cycle_length":20, "current_season":"spring", "next_winter_at":20, "maturity":0.0 }

// each layer: { "description": "...rule...", "items": [] }

"scoring": {
  "formula": "branch_health = sum(fruit_weights) / (sum(fruit_weights) + abs(sum(rotten_weights)))",
  "special_case": "if fruits = 0 and rotten = 0 -> health = 0.50 (neutral)",
  "flower_rule": "flower that doesn't become fruit in 1 cycle (max(5, 20-modules) steps) falls",
  "seed_weight": 0.01,
  "thresholds": { "low_risk":">= 0.85", "moderate_risk":"0.70 - 0.84",
                  "high_risk":"0.50 - 0.69", "critical":"< 0.50" },
  "thresholds_by_season": {
    "spring": { "proceed":">= 0.50", "alert":"< 0.50" },
    "summer": { "proceed":">= 0.85", "alert":"0.70-0.84", "block":"< 0.70" },
    "autumn": { "proceed":">= 0.85", "alert":"0.70-0.84", "block":"< 0.70" },
    "winter": { "proceed":">= 0.85", "resolve":"0.70-0.84",
                "must_resolve":"0.50-0.69", "block_all":"< 0.50" } },
  "by_face": {}
}
```

Item templates (exact shapes):
```jsonc
seed:        { "id":"S-001", "decision":"", "path":"root|permanent", "fruits_enabled":[], "origin":"0001", "weight":0.01 }
root:        { "id":"R-001", "decision":"", "origin":"0001", "survived_steps":0, "face":"FACE", "weight":1.0 }
trunk:       { "id":"T-001", "decision":"", "origin":"00XX", "survived_steps":0, "weight":0.65, "face":"FACE" }
branch:      { "id":"B-FACE", "face":"FACE", "health":0.50, "fruit_count":0, "rotten_count":0, "assessment":"neutral — no fruits yet" }
flower:      { "id":"FL-001", "description":"", "origin":"00XX", "deadline_step":"00YY", "weight":0.05, "face":"FACE" }
fruit:       { "id":"F-001", "decision":"", "origin":"00XX", "age_steps":0, "weight":0.20, "face":"FACE" }
rotten:      { "id":"ROT-001", "ref":"TD-001", "description":"", "severity":"high|medium|low", "weight":-0.30, "face":"FACE", "discovered":"00XX", "age_steps":0 }
dead_branch: { "id":"DB-001", "ref":"TD-XXX|BACKLOG", "description":"", "age_steps":10, "action":"prune|revive|escalate|transplant|freeze", "moved_to":"PODADOS.md" }
fallen_leaf: { "id":"LF-001", "decision":"", "origin":"00XX", "replaced_at":"00YY", "replaced_by":"", "lifespan_steps":0, "face":"FACE" }
```

Note a deliberate inconsistency to preserve: the methodology floor is **85%**, but the filled
example CLAUDE uses **75% (Go/testify)** — real projects override the default; a default is never
ignored, only overridden by an explicit spec.

