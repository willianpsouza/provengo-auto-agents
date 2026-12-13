# Platform Gaps — Execution Plan

Goal: close the gaps that keep PAA an *advisory* tool and move it toward a real
*development platform*. Ordered by (unblocks-others × cheapness) then reliability then size.

Protocol: implement one item → re-run its **Done-check** → record evidence here → only then next.
No item is DONE without executed evidence (§29 / AGENTS.md).

Source: E2E audit + probe read of 2026-12-13 (investigator `scan.go`, dashboard pages, executions API).

---

## Order

### 1. Probe: multi-subdir + pyproject libraries  (gap A1+A2)  — status: ✅ DONE (2026-12-13)
- **Why first**: cheapest, unblocks A4/C4; today PAA is blind to its own deps.
- **Change**: `investigator/internal/scan.go` `Libs()` (and tech/lang detection) descend one
  level into common subproject dirs (`backend/`, `frontend/`, `api/`, `web/`, `server/`, `cmd/`,
  services) with a bounded depth + skipDirs; add `pyproject.toml` parsing ([project.dependencies]
  + known PEP 621 / poetry tables); tag each lib with its subpath.
- **Done-check**:
  - `curl .../projects` → ProvengoAutoAgents `facts.libs.libraries` is a non-empty list (pyproject deps).
  - ProvengoManager `facts.libs.libraries` includes backend go.mod deps AND frontend package.json deps.
  - System page "Facts by probe" `libs · 91` unchanged (no regression).
  - Project detail → Libraries count > 0 for PAA and ProvengoManager.
  - investigator Go tests/build green; no touch of unrelated host containers.
- **Evidence (2026-12-13, live reprobe via supervisor reload)**:
  - `scan.go`: `projectDirs` (depth<=2, skipDirs) + `langsInDir` + `libsInDir` (subpath-prefixed) +
    `parsePyproject` (PEP 621 dependencies + optional-dependencies + poetry; `matchBracket` handles
    `]` inside extras like `psycopg[binary,pool]`); `package.json` now reads devDependencies too.
    Cap raised 40→200 in `main.go` so multi-service monorepos aren't truncated.
  - PAA libs: None → **35** ((root) pyproject 24 + frontend 6 + investigator go.mod 5).
  - ProvengoManager libs: None → **89 across 11 subprojects** (backend 20, frontend 30, collector,
    e2e_tests, eventlogger, housekeeping, manual, metricsservice, speedserver, supervisor, wsservice).
  - No regression: monitor facts_by_kind all 7 probes × 91; db 7/100; investigator instances 1.
  - `go build`/`go vet` clean; `scan_test.go` 3 tests pass (monorepo subdirs, pyproject+poetry, vendored-skip).

### 2. Populate capability profile from facts  (gap A4)  — status: ✅ DONE (2026-12-13)
- **Why**: project.languages/frameworks/build_cmd/test_cmd never filled → UI all "—", agent routing blind.
- **Change**: on onboard/refresh, map facts (`tech`, `libs`, `tests`, subdir detection from #1) into
  the projects row (languages, frameworks, build_cmd, test_cmd).
- **Done-check**:
  - projects list: onboarded projects show non-empty Languages + Frameworks.
  - ProvengoManager detail "Capability profile" shows Go/Next.js etc, not "—".
  - pytest green.
- **Evidence (2026-12-13)**:
  - `projects/__init__.py`: `profile_from_facts(facts)` derives languages (tech langs), frameworks
    (lib-name markers, subpath-prefix stripped), build/test cmds (tests.frameworks → else language),
    summary (readme); hooked into `import_existing_tree` → `repo.save_capability` (light update, does
    not touch status/onboarded_by). `repo.save_capability` added.
  - Backfilled all 18 tree-imported projects via re-running POST /projects/onboard-existing-trees
    (idempotent) after an API restart (container has no --reload; src mounted ro).
  - 18/18 populated. ProvengoManager: Go, TypeScript/JavaScript · Next.js, React, TailwindCSS,
    Zustand, chi · build `go build ./...` test `go test ./...`. ProvengoPay also Rust.
  - UI binding unchanged (`proj.languages?.join(", ") || "—"`) → now renders values.
  - 5 unit tests (`tests/unit/test_profile_from_facts.py`); full suite 43 green; ruff clean.
- **Follow-up (not a #2 bug)**: ProvengoDigitals stayed empty — it is Flutter/Dart; the `tech`/`libs`
  probes don't detect `pubspec.yaml`. Cheap probe-coverage gap → item 6 below.

### 6. Probe coverage: Dart/Flutter (pubspec)  — status: ✅ DONE (2026-12-13)
- **Change**: `scan.go` detect Dart via `pubspec.yaml` (lang "dart"); parse its `dependencies:` for libs.
- **Done-check**: ProvengoDigitals tech includes "dart"; libs non-empty; capability backfill populates it.
- **Evidence (2026-12-13)**: `scan.go` `langsInDir` detects `pubspec.yaml`→dart; `parsePubspec` reads
  dependencies + dev_dependencies (skips the flutter/flutter_test SDK pseudo-entries), indent-based,
  no YAML dep. `profile_from_facts` maps dart→Dart. Live reprobe: ProvengoDigitals tech ['dart'],
  8 libs (camera, flutter_tesseract_ocr, image, path_provider, …); after backfill languages ['Dart'].
  **No onboarded project is left with an empty capability profile.** investigator tests 4 green.

### 3. Execution reaper — kill stuck PENDING  (gap C2)  — status: ✅ DONE (2026-12-13)
- **Why**: 5 PENDING stuck (oldest 2026-12-12 14:46); no timeout/retry → reliability hole.
- **Change**: background sweep (or lifespan task) that transitions PENDING older than a TTL to
  FAILED (reason=timeout); guard new runs with a deadline. Config via settings.
- **Done-check**:
  - the 5 current stale pendings resolved (FAILED/timeout), not silently deleted.
  - unit test: a run past TTL auto-transitions.
  - Overview "Awaiting approval"/pending counts reflect reality.
- **Evidence (2026-12-13)**:
  - `executions.fail_stale(url, ttl)`: `UPDATE ... SET status='FAILED' WHERE status IN
    ('PENDING','RUNNING') AND updated_at < now() - make_interval(secs=>ttl) RETURNING ...`, plus an
    `execution.timeout` event per reaped run. AWAITING_APPROVAL excluded (HITL may wait for a human).
  - Root cause of the stuck rows: `tests/integration/test_reliability.py::test_record_start_is_idempotent`
    inserts a `reliability-test` PENDING and never finishes it — test litter, not a crash.
  - Lifespan runs a reaper background task (same pattern as the sink): every
    `reaper_interval_seconds` (60) calls fail_stale with `execution_ttl_seconds` (1800). Settings:
    `reaper_enabled`, `execution_ttl_seconds`, `reaper_interval_seconds`. Metric `executions_reaped_total`.
  - Live: PENDING 5 → 0 (resolved to FAILED, not deleted); metric exposed; 0.0 reaped at a clean start.
  - `tests/integration/test_reaper.py`: old PENDING+RUNNING → FAILED; fresh PENDING + old
    AWAITING_APPROVAL spared; timeout event recorded. Full suite 44 green; no new lint.

### 4. Workflows gallery: add debate + decomposition  (gap B/C5)  — status: ✅ DONE (2026-12-13)
- **Why**: both exist in API, invisible in /workflows (shows only 3 of 5). Cheap UI + favicon nit.
- **Change**: render debate + dynamic-decomposition DAGs in `frontend/app/workflows`; add favicon.
- **Done-check**: /workflows shows 5 DAGs incl debate + decomposition; favicon 404 gone (console clean).
- **Evidence (2026-12-13)**: the gallery is API-driven (`GET /api/v1/workflows`, static catalogue), so
  the fix was server-side — added `debate` (start→propose→rebut→arbiter→human_approval→end, with the
  arbiter→propose round loop) and `decomposition` (start→plan→worker·1/2/3→aggregate→end) graphs.
  `frontend/app/icon.svg` added (Next app-router auto-wires the favicon). Browser: /workflows renders
  all 5 DAGs; console 0 errors on both home and /workflows (the /favicon.ico 404 is gone).

### 5. Close the loop — apply change back to the repo  (gap C1)  — status: ✅ DONE (2026-12-13)
- **Why**: biggest. Pipeline writes to `workspaces/`, nothing lands in the project repo → advisory only.
- **Change (design before code)**: pipeline/council output → a git branch + diff inside a clone of the
  target project, HITL-gated, **never auto-push/merge** (human approval required; honors AGENTS.md).
  Surface the diff + "create branch/PR" as an explicit, approved action.
- **Done-check** (to refine at design): run pipeline vs a project → produces a reviewable branch/diff
  in that project's workspace, gated; no push without explicit human approval.
- **Design (approved: B1 + B2, validate on GoObjectStorage3)**: the project repo is never written by
  the agent. It is cloned offline (`git clone --no-hardlinks`, confined to WORKSPACES) onto a new
  branch `paa/<exec8>`; the agent edits the clone (workspace-write); a single-module Go project is
  built/tested in the sandbox (go.work multi-module is not faked — gate "not verified"); the change
  is committed and a unified diff persisted as the CHANGE.diff artifact. **B2 landing** is a separate,
  explicit, human-triggered action: `git -C <proj> fetch <clone> <branch>:<branch>` creates a LOCAL
  branch ref in the real repo — no push, no checkout, no merge, working tree untouched; refuses to
  clobber an existing branch; reversible with `git branch -D`. B3 (PR to a remote) is deferred.
- **Evidence (2026-12-13)**:
  - Bridge: `/project/clone`, `/workspace/commit-diff`, `/project/land-branch` (confined; `_git`
    helper; clone reports `has_go_work`; commit excludes `.gocache/.gopath/.config` scratch; sandbox
    env `GOTELEMETRY=off` and drops `-mod=mod` under workspace mode). Client: clone_project/
    commit_diff/land_branch. Workflow `project_change.py`; API `POST /projects/{id}/propose-change`
    and `POST /projects/{id}/apply-change`. UI: project detail "Propose code change" + gated Apply.
  - Plumbing validated deterministically first (clone → edit → commit-diff → land → branch ref in the
    real repo, HEAD untouched, no push), then end-to-end with real codex codegen on GoObjectStorage3:
    requirement "add docs/HEALTH.md", status COMPLETED, diff = only `docs/HEALTH.md` (clean, no
    toolchain scratch), codex found the project's real `/health` + `/ready` endpoints and ports.
    apply-change landed `paa/<exec>` as a local ref (tip = the PAA commit), working tree clean.
  - Honest gate (§30): a go.work multi-module project is reported "not verified" rather than a faked
    build pass; a single-module Go change would run build+test and fail→FAILED if it does not compile.
  - Test branch + workspaces cleaned up after validation; GoObjectStorage3 back to master only.
  - **Deferred**: generic build/test for multi-module (go.work) and non-Go projects (use the project's
    own build_cmd/test_cmd from #2); B3 PR-to-remote.

---

## Known-deferred (NOT in scope — do not relist as new gaps)
- MCP adapters (user-deferred, phase4-backlog)
- raw external API keys (OpenAI/Anthropic/Google)
- Gemini CLI (unsupported)
