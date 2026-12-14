"""FastAPI management API (§21). Localhost-bound, anti-DNS-rebind, structured errors."""
from __future__ import annotations

import asyncio
import json as _json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from provengo import virtue_tree as vt
from provengo.engine.execution import run_single_agent
from provengo.engine.orchestration import load_registry
from provengo.observability import metrics
from provengo.observability.logging import configure_logging, get_logger
from provengo.persistence.repositories import executions as exe_repo
from provengo.persistence.repositories import project_facts as fact_repo
from provengo.persistence.repositories import projects as proj_repo
from provengo.persistence.repositories import virtue_tree as vt_repo
from provengo.providers.gateway import build_default_gateway
from provengo.settings import get_settings
from provengo.workflows.engineering_council.run import run_council

log = get_logger("api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    from provengo.observability.tracing import init_tracing
    init_tracing(s)
    log.info("api.startup", env=s.env, port=s.api_port)

    # Investigator sink (ADR-0004): consume project facts off NATS and persist
    # them here, through the data layer, on a pooled connection.
    sink_stop = asyncio.Event()
    sink_task: asyncio.Task[None] | None = None
    if s.investigator_sink_enabled:
        from provengo import sink as sink_mod

        async def _run_sink() -> None:
            try:
                await sink_mod.run(s, sink_stop)
            except Exception:  # noqa: BLE001 — sink failure must not crash the API
                log.exception("sink.crashed")

        sink_task = asyncio.create_task(_run_sink())

    # Execution reaper (§13): periodically fail runs stuck PENDING/RUNNING past the TTL.
    reaper_stop = asyncio.Event()
    reaper_task: asyncio.Task[None] | None = None
    if s.reaper_enabled:
        from provengo.persistence.repositories import executions as _exe_repo

        async def _run_reaper() -> None:
            while not reaper_stop.is_set():
                try:
                    ids = await _exe_repo.fail_stale(s.database_url, s.execution_ttl_seconds)
                    if ids:
                        metrics.executions_reaped_total.inc(len(ids))
                        log.warning("execution.reaped", count=len(ids), ids=ids[:10])
                except Exception:  # noqa: BLE001 — a reaper hiccup must not crash the API
                    log.exception("reaper.error")
                try:
                    await asyncio.wait_for(reaper_stop.wait(), timeout=s.reaper_interval_seconds)
                except TimeoutError:
                    pass

        reaper_task = asyncio.create_task(_run_reaper())

    yield

    sink_stop.set()
    reaper_stop.set()
    for task in (sink_task, reaper_task):
        if task is not None:
            try:
                await asyncio.wait_for(task, timeout=5)
            except (TimeoutError, asyncio.CancelledError):
                task.cancel()
    log.info("api.shutdown")


app = FastAPI(
    title="ProvengoAutoAgents",
    version="0.1.0",
    description="Local Multi-Provider AI Agent Orchestration Platform",
    lifespan=lifespan,
)
app.add_middleware(TrustedHostMiddleware,
                   allowed_hosts=get_settings().allowed_hosts + ["*.localhost"])
# Dashboard (localhost:3100) is a separate origin; allow it to read the live SSE
# stream and to drive the mutations it exposes (register, scaffold, onboard, cancel,
# apply-coverage). Origin stays pinned to the local dashboard.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3100", "http://127.0.0.1:3100"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ExecuteRequest(BaseModel):
    agent_id: str = "architect"
    requirement: str
    project_id: str | None = None


class CouncilRequest(BaseModel):
    requirement: str
    auto_approve: bool = True
    project_id: str | None = None


async def _tag_project(execution_id: str | None, project_id: str | None) -> None:
    if execution_id and project_id:
        await exe_repo.set_execution_project(get_settings().database_url,
                                             execution_id, project_id)


def _run_ok(status: Any) -> bool | None:
    """Map a run status to fruit (True) / rotten (False) / unknown (None)."""
    if not status:
        return None
    s = str(status).lower()
    if any(k in s for k in ("complet", "success", "passed", "done")) or s == "ok":
        return True
    if any(k in s for k in ("fail", "error", "reject", "abort")):
        return False
    return None


async def _record_run(result: dict[str, Any], project_id: str | None,
                      requirement: str, face: str = "GENERAL") -> None:
    """Tag the execution with its project and record the run as a Virtue Tree step."""
    exec_id = result.get("execution_id")
    await _tag_project(exec_id, project_id)
    if not project_id:
        return
    ok = _run_ok(result.get("status"))
    if ok is None:
        return  # don't fabricate a fruit/rotten from an unknown status
    db = get_settings().database_url
    tree = await vt_repo.get_tree(db, project_id)
    if not tree:
        return  # project not onboarded -> no tree seeded yet
    vt.record_step(tree, face=face, ok=ok, decision=(requirement or "")[:120],
                   origin=(exec_id or "")[:8])
    await vt_repo.upsert_tree(db, project_id, tree)


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/metrics")
async def prometheus_metrics() -> Response:
    body, content_type = metrics.render()
    return Response(content=body, media_type=content_type)


async def _investigator_instances() -> int | None:
    """Count live investigatord NATS clients via the NATS monitoring port.
    Returns None if the monitor is unreachable, so one missing probe doesn't
    sink the whole snapshot."""
    url = os.getenv("NATS_MONITOR_URL", "http://nats:8222").rstrip("/") + "/connz"

    def _fetch() -> int:
        import json as j
        import urllib.request
        with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310 — fixed local monitor
            data = j.load(r)
        named = sum(1 for c in data.get("connections", [])
                    if str(c.get("name", "")).startswith("investigatord"))
        return named or int(data.get("num_connections", 0))

    try:
        return await asyncio.to_thread(_fetch)
    except Exception:  # noqa: BLE001 — monitoring is best-effort
        return None


@app.get("/api/v1/internal/monitor")
async def monitor() -> dict[str, Any]:
    """Operational snapshot for the dashboard. Surfaces the two ways the investigator
    load can take the API down: orphaned investigatord copies (instances should be 1;
    a reload that leaks one makes the fact fan-out multiply) and Postgres connection
    exhaustion (every fact opens a fresh connection, so hundreds of projects crowd the
    max_connections ceiling). Cheap enough to poll."""
    s = get_settings()
    st = await fact_repo.stats(s.database_url)
    dbc = await fact_repo.db_connections(s.database_url)
    instances = await _investigator_instances()
    metrics.investigator_instances.set(instances if instances is not None else 0)
    return {
        "investigator": {
            "instances": instances,          # None => NATS monitor unreachable
            "expected": 1,
            "ok": instances is not None and instances <= 1,
        },
        "facts": st,
        "db_connections": dbc,
    }


@app.get("/api/v1/ready")
async def ready() -> dict[str, Any]:
    s = get_settings()
    gw = build_default_gateway(s)
    statuses = await gw.health_all()
    ready_ok = any(st.healthy for st in statuses.values())
    return {"ready": ready_ok, "providers": {k: v.model_dump() for k, v in statuses.items()}}


@app.get("/api/v1/providers")
async def providers() -> list[dict[str, Any]]:
    s = get_settings()
    gw = build_default_gateway(s)
    health = await gw.health_all()
    return [
        {
            "id": p.id,
            "kind": p.kind.value,
            "billing_mode": p.billing_mode.value,
            "health": health[p.id].model_dump(),
        }
        for p in gw.list_providers()
    ]


@app.get("/api/v1/models")
async def models() -> list[dict[str, Any]]:
    s = get_settings()
    gw = build_default_gateway(s)
    out: list[dict[str, Any]] = []
    for p in gw.list_providers():
        try:
            for m in await p.list_models():
                out.append({"provider": p.id, **m.model_dump()})
        except Exception as exc:  # noqa: BLE001
            log.warning("models.list_failed", provider=p.id, error=str(exc))
    return out


@app.get("/api/v1/agents")
async def agents() -> list[dict[str, Any]]:
    reg = load_registry(get_settings())
    return [a.model_dump(exclude={"system_prompt"}) for a in reg.list()]


@app.get("/api/v1/skills")
async def skills() -> list[dict[str, Any]]:
    from provengo.engine.skills import load_skills

    reg = load_skills()
    return [s.model_dump(exclude={"body_text"}) for s in reg.list()]


@app.post("/api/v1/workflows/{workflow_id}/execute")
async def execute(workflow_id: str, body: ExecuteRequest) -> dict[str, Any]:
    s = get_settings()
    # Reserved multi-step workflows (this dynamic route would otherwise shadow them).
    if workflow_id == "software-engineering-pipeline":
        from provengo.workflows.software_engineering.pipeline import run_software_pipeline
        result = await run_software_pipeline(s, body.requirement)
        await _record_run(result, body.project_id, body.requirement, "BACKEND")
        return result
    if workflow_id == "full-stack-pipeline":
        from provengo.workflows.fullstack.pipeline import run_fullstack_pipeline
        result = await run_fullstack_pipeline(s, body.requirement)
        await _record_run(result, body.project_id, body.requirement, "BACKEND")
        return result
    if workflow_id == "engineering-council":
        _, result = await run_council(s, body.requirement, auto_approve=True)
        await _record_run(result, body.project_id, body.requirement, "ARCHITECTURE")
        return result
    try:
        final = await run_single_agent(
            s, body.agent_id, body.requirement, workflow_id=workflow_id
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"agent not found: {exc}") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    await _record_run(
        {"execution_id": final.get("execution_id"), "status": final.get("status")},
        body.project_id, body.requirement, "BACKEND")
    return {
        "execution_id": final.get("execution_id"),
        "status": final.get("status"),
        "results": [r.model_dump() for r in final.get("agent_results", [])],
    }


@app.post("/api/v1/workflows/engineering-council/execute")
async def council(body: CouncilRequest) -> dict[str, Any]:
    s = get_settings()
    _, result = await run_council(s, body.requirement, auto_approve=body.auto_approve)
    await _record_run(result, body.project_id, body.requirement, "ARCHITECTURE")
    return result


class DebateRequest(BaseModel):
    requirement: str
    rounds: int = 2
    auto_approve: bool = True
    project_id: str | None = None


@app.post("/api/v1/workflows/debate/execute")
async def debate(body: DebateRequest) -> dict[str, Any]:
    from provengo.workflows.debate.run import run_debate
    s = get_settings()
    rounds = max(1, min(4, body.rounds))  # bound rounds to keep latency/cost predictable
    _, result = await run_debate(s, body.requirement, rounds=rounds,
                                 auto_approve=body.auto_approve)
    await _record_run(result, body.project_id, body.requirement, "ARCHITECTURE")
    return result


class DecompositionRequest(BaseModel):
    requirement: str
    project_id: str | None = None


@app.post("/api/v1/workflows/decomposition/execute")
async def decomposition(body: DecompositionRequest) -> dict[str, Any]:
    from provengo.workflows.decomposition.run import run_decomposition
    s = get_settings()
    _, result = await run_decomposition(s, body.requirement)
    await _record_run(result, body.project_id, body.requirement, "ARCHITECTURE")
    return result


class PipelineRequest(BaseModel):
    requirement: str
    workspace: str = "task-api"
    project_id: str | None = None


@app.post("/api/v1/workflows/software-engineering-pipeline/execute")
async def software_pipeline(body: PipelineRequest) -> dict[str, Any]:
    from provengo.workflows.software_engineering.pipeline import run_software_pipeline

    s = get_settings()
    result = await run_software_pipeline(s, body.requirement, workspace=body.workspace)
    await _record_run(result, body.project_id, body.requirement, "BACKEND")
    return result


class FullstackRequest(BaseModel):
    requirement: str
    app: str = "fullstack-app"
    stack: str | None = None
    project_id: str | None = None


@app.post("/api/v1/workflows/full-stack-pipeline/execute")
async def fullstack_pipeline(body: FullstackRequest) -> dict[str, Any]:
    from provengo.workflows.fullstack.pipeline import run_fullstack_pipeline

    s = get_settings()
    result = await run_fullstack_pipeline(s, body.requirement, app=body.app,
                                          stack_name=body.stack)
    await _record_run(result, body.project_id, body.requirement, "BACKEND")
    return result


@app.get("/api/v1/executions")
async def executions(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    s = get_settings()
    return await exe_repo.list_executions(s.database_url, limit=limit, offset=offset)


@app.get("/api/v1/executions/{execution_id}")
async def execution_detail(execution_id: str) -> dict[str, Any]:
    s = get_settings()
    exe = await exe_repo.get_execution(s.database_url, execution_id)
    if exe is None:
        raise HTTPException(status_code=404, detail="execution not found")
    return exe


@app.post("/api/v1/executions/{execution_id}/cancel")
async def cancel_execution(execution_id: str) -> dict[str, Any]:
    """Cooperatively cancel a running execution (§13). Nodes short-circuit to CANCELLED at
    their next entry; a run not active in this process cannot be cancelled cooperatively."""
    from provengo.engine import cancellation
    s = get_settings()
    exe = await exe_repo.get_execution(s.database_url, execution_id)
    if exe is None:
        raise HTTPException(status_code=404, detail="execution not found")
    requested = cancellation.request_cancel(execution_id)
    return {"ok": True, "execution_id": execution_id, "cancelling": requested,
            "note": None if requested else "not active in this process"}


@app.get("/api/v1/artifacts/{artifact_id}")
async def artifact_content(artifact_id: str) -> dict[str, Any]:
    from pathlib import Path

    s = get_settings()
    meta = await exe_repo.get_artifact_meta(s.database_url, artifact_id)
    if meta is None:
        raise HTTPException(status_code=404, detail="artifact not found")
    # Confine reads to the artifact store root.
    root = Path("/app/artifacts").resolve()  # noqa: ASYNC240
    p = Path(meta["path"]).resolve()  # noqa: ASYNC240
    if root not in p.parents:
        raise HTTPException(status_code=403, detail="artifact path outside store")
    content = p.read_text(errors="replace")[:100000] if p.is_file() else ""  # noqa: ASYNC240
    return {**meta, "content": content}


@app.get("/api/v1/stream/events")
async def stream_events(request: Request) -> EventSourceResponse:
    """Server-Sent Events: live global activity feed (§21, §22). Tails execution_events."""
    s = get_settings()

    async def gen() -> AsyncIterator[dict[str, str]]:
        last = await exe_repo.max_event_id(s.database_url)
        while True:
            if await request.is_disconnected():
                break
            rows = await exe_repo.list_events_after(s.database_url, last, limit=100)
            for r in rows:
                last = max(last, int(r["id"]))
                yield {"event": "activity", "data": _json.dumps(r, default=str)}
            await asyncio.sleep(1.0)

    return EventSourceResponse(gen())


class RegisterProjectRequest(BaseModel):
    path: str                      # directory name relative to the bridge PROJECTS_ROOT
    name: str | None = None


class OnboardRequest(BaseModel):
    runtime: str = "codex"         # codex | claude


@app.get("/api/v1/projects/candidates")
async def project_candidates() -> dict[str, Any]:
    from provengo import projects as projects_mod
    try:
        return await projects_mod.candidates(get_settings())
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502,
                            detail=f"agent-bridge unavailable: {type(exc).__name__}") from exc


@app.get("/api/v1/projects/archived-names")
async def archived_project_names() -> dict[str, list[str]]:
    """Directory names the investigator mapper must skip (no probe). Polled by investigatord
    each scan cycle; on failure it probes everything (safe default)."""
    return {"names": await proj_repo.archived_names(get_settings().database_url)}


@app.get("/api/v1/projects")
async def list_projects_route() -> list[dict[str, Any]]:
    s = get_settings()
    projects = await proj_repo.list_projects(s.database_url)
    facts = await fact_repo.all_facts_by_name(s.database_url)
    for p in projects:
        p["facts"] = facts.get(p["path"], {})
    return projects


@app.post("/api/v1/projects")
async def register_project(body: RegisterProjectRequest) -> dict[str, Any]:
    name = body.name or body.path.rstrip("/").split("/")[-1]
    return await proj_repo.create_project(get_settings().database_url, name, body.path)


class ScaffoldRequest(BaseModel):
    name: str
    stack: str = "empty"           # empty | go | python | node


_STACK_LANGS = {"go": ["Go"], "python": ["Python"], "node": ["JavaScript"]}


@app.post("/api/v1/projects/scaffold", status_code=201)
async def scaffold_project_route(body: ScaffoldRequest) -> dict[str, Any]:
    """Create a brand-new project from zero: scaffold a host directory (via the bridge),
    register it, and seed a Virtue Tree. The on-ramp a new build (e.g. a CRM) starts from."""
    from provengo import projects as projects_mod
    s = get_settings()
    try:
        res = await projects_mod.scaffold(s, body.name, body.stack)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502,
                            detail=f"agent-bridge unavailable: {type(exc).__name__}") from exc
    name = res.get("name", body.name)
    proj = await proj_repo.create_project(s.database_url, name, name)
    faces, roots = vt.faces_and_roots(
        {"languages": _STACK_LANGS.get(body.stack.lower(), []), "frameworks": [], "summary": ""})
    tree = vt.init_from_faces(faces, roots)
    await vt_repo.upsert_tree(s.database_url, proj["id"], tree)
    return {"ok": True, "project": proj, "scaffold": res}


@app.get("/api/v1/projects/{project_id}")
async def project_detail(project_id: str) -> dict[str, Any]:
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    proj["runs"] = await exe_repo.list_project_executions(s.database_url, project_id)
    proj["facts"] = await fact_repo.facts_for_name(s.database_url, proj["path"])
    return proj


class ArchiveRequest(BaseModel):
    archived: bool = True


@app.post("/api/v1/projects/{project_id}/archive")
async def archive_project(project_id: str, body: ArchiveRequest) -> dict[str, Any]:
    """Archive (or restore) a project so the investigator stops (or resumes) probing its
    directory. Takes effect on the mapper's next scan cycle."""
    s = get_settings()
    if not await proj_repo.set_archived(s.database_url, project_id, body.archived):
        raise HTTPException(status_code=404, detail="project not found")
    return {"ok": True, "archived": body.archived}


@app.post("/api/v1/projects/{project_id}/onboard")
async def onboard_project(project_id: str, body: OnboardRequest) -> dict[str, Any]:
    from provengo import projects as projects_mod
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    return await projects_mod.onboard(s, project_id, proj["path"], runtime=body.runtime)


class ProposeChangeRequest(BaseModel):
    requirement: str
    runtime: str = "codex"


@app.post("/api/v1/projects/{project_id}/propose-change")
async def propose_change(project_id: str, body: ProposeChangeRequest) -> dict[str, Any]:
    """Close-the-loop (§C1): propose a real code change to the project in an isolated clone and
    persist a reviewable diff. Does NOT touch the project repo — landing is a separate step."""
    from provengo.workflows.project_change import run_project_change
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    try:
        return await run_project_change(s, project_id, proj["path"], body.requirement,
                                        languages=proj.get("languages") or [],
                                        runtime=body.runtime)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502,
                            detail=f"agent-bridge unavailable: {type(exc).__name__}") from exc


class ApplyChangeRequest(BaseModel):
    execution_id: str


@app.post("/api/v1/projects/{project_id}/apply-change")
async def apply_change(project_id: str, body: ApplyChangeRequest) -> dict[str, Any]:
    """B2 landing (explicit human action): fetch the proposed branch into the real project repo as a
    LOCAL branch ref only — no push, no checkout, no merge. The working tree stays untouched."""
    from provengo.providers.agent_runtime import bridge_client
    from provengo.workflows.project_change import branch_for, workspace_for
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    client = bridge_client(s.agent_bridge_url, s.agent_bridge_token)
    try:
        return await client.land_branch(proj["path"], workspace_for(body.execution_id),
                                        branch_for(body.execution_id))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502,
                            detail=f"agent-bridge unavailable: {type(exc).__name__}") from exc


@app.post("/api/v1/projects/onboard-existing-trees")
async def onboard_existing_trees() -> dict[str, Any]:
    """Light-onboard every investigated project that already carries a virtue-tree.json:
    register it and import its real tree (no agent run). Auto-discovers candidates from
    the investigator's facts, so new ones are picked up without a hardcoded list."""
    from provengo import projects as projects_mod
    s = get_settings()
    names = sorted(await fact_repo.all_facts_by_name(s.database_url))
    apps: dict[str, Any] = {}
    imported = 0
    for name in names:
        res = await projects_mod.import_existing_tree(s, name)
        if res.get("ok"):
            imported += 1
            apps[name] = {"faces": res["faces"]}
    return {"ok": True, "scanned": len(names), "imported": imported, "apps": apps}


@app.get("/api/v1/projects/{project_id}/runtime")
async def project_runtime(project_id: str) -> dict[str, Any]:
    """Live technologies + docker compose status + README description (via host bridge)."""
    from provengo import projects as projects_mod
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    try:
        return await projects_mod.runtime(s, proj["path"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502,
                            detail=f"agent-bridge unavailable: {type(exc).__name__}") from exc


@app.get("/api/v1/projects/{project_id}/virtue-tree")
async def project_virtue_tree(project_id: str) -> dict[str, Any]:
    """The project's Virtue Tree v2.1 (recomputed on read). 404 if not onboarded yet."""
    s = get_settings()
    tree = await vt_repo.get_tree(s.database_url, project_id)
    if tree is None:
        raise HTTPException(status_code=404,
                            detail="no virtue tree — onboard the project first")
    return vt.recompute(tree)


@app.post("/api/v1/projects/{project_id}/virtue-tree/seed")
async def seed_virtue_tree(project_id: str) -> dict[str, Any]:
    """Seed/refresh a tree from the project's already-stored onboarding profile.

    No bridge/subscription call — reuses persisted languages/frameworks/build_cmd.
    """
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    profile = {
        "languages": proj.get("languages") or [],
        "frameworks": proj.get("frameworks") or [],
        "build_cmd": proj.get("build_cmd"),
        "summary": proj.get("summary") or "",
    }
    faces, roots = vt.faces_and_roots(profile)
    tree = vt.init_from_faces(faces, roots)
    await vt_repo.upsert_tree(s.database_url, project_id, tree)
    return {"ok": True, "faces": faces, "roots": roots}


@app.post("/api/v1/projects/{project_id}/virtue-tree/import")
async def import_virtue_tree(project_id: str, body: dict[str, Any]) -> dict[str, Any]:
    """Import an external virtue-tree.json artifact into this project's PAA v2.1 tree.

    Health is recomputed from the artifact's fruit/rotten atoms by PAA's own engine, so the
    import doubles as a validation of the model against a real, independently-scored tree.
    """
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    tree = vt.import_external(body)
    await vt_repo.upsert_tree(s.database_url, project_id, tree)
    return {"ok": True, "faces": len(tree["branches"]["items"]),
            "fruits": len(tree["healthy_fruits"]["items"]),
            "rotten": len(tree["rotten_fruits"]["items"]),
            "season": tree["growth"]["current_season"], "phase": tree["growth"]["phase"]}


class ApplyCoverageRequest(BaseModel):
    coverage_pct: float | None = None


@app.post("/api/v1/projects/{project_id}/virtue-tree/apply-coverage")
async def apply_coverage_to_tree(
    project_id: str, body: ApplyCoverageRequest | None = None,
) -> dict[str, Any]:
    """Wire measured line coverage into the project's tree (TESTS face). Reads the investigator's
    committed-coverage fact unless coverage_pct is supplied. Seeds a tree from the profile if
    none exists yet."""
    s = get_settings()
    proj = await proj_repo.get_project(s.database_url, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="project not found")
    pct = body.coverage_pct if body and body.coverage_pct is not None else None
    if pct is None:
        facts = await fact_repo.facts_for_name(s.database_url, proj["path"])
        pct = ((facts.get("tests") or {}).get("tests") or {}).get("coverage_pct")
    if pct is None:
        raise HTTPException(
            status_code=422,
            detail="no coverage available — commit a coverage report or pass coverage_pct")
    tree = await vt_repo.get_tree(s.database_url, project_id)
    if tree is None:
        faces, roots = vt.faces_and_roots({
            "languages": proj.get("languages") or [], "frameworks": proj.get("frameworks") or [],
            "build_cmd": proj.get("build_cmd"), "summary": proj.get("summary") or ""})
        tree = vt.init_from_faces(faces, roots)
    tree = vt.apply_coverage(tree, float(pct))
    await vt_repo.upsert_tree(s.database_url, project_id, tree)
    tb = next((b for b in tree["branches"]["items"] if b["face"] == "TESTS"), None)
    return {"ok": True, "coverage_pct": round(float(pct), 1),
            "tests_branch_health": tb["health"] if tb else None}


@app.get("/api/v1/projects/{project_id}/virtue-tree/entry")
async def project_entry_assessment(project_id: str, face: str = "BACKEND") -> dict[str, Any]:
    """Princípio Zero: health-at-entry for a face (risk + recommended action)."""
    s = get_settings()
    tree = await vt_repo.get_tree(s.database_url, project_id)
    if tree is None:
        raise HTTPException(status_code=404, detail="no virtue tree — onboard first")
    return vt.entry_assessment(vt.recompute(tree), face.upper())


class EvalRequest(BaseModel):
    provider_ids: list[str] | None = None


@app.post("/api/v1/evaluations")
async def run_eval(body: EvalRequest) -> dict[str, Any]:
    from provengo.evaluations import run_evaluation

    s = get_settings()
    return await run_evaluation(s, provider_ids=body.provider_ids)


@app.get("/api/v1/evaluations")
async def list_eval() -> dict[str, Any]:
    from provengo.evaluations import aggregate

    s = get_settings()
    return {"aggregate": await aggregate(s)}


@app.get("/api/v1/workflows")
async def workflows() -> list[dict[str, Any]]:
    """Static workflow catalogue + graph topology (nodes/edges) for the dashboard."""
    return [
        {"id": "single-agent", "nodes": ["start", "agent", "end"],
         "edges": [["start", "agent"], ["agent", "end"]]},
        {"id": "engineering-council",
         "nodes": ["start", "llama", "codex", "anthropic", "consolidate",
                   "human_approval", "end"],
         "edges": [["start", "llama"], ["start", "codex"], ["start", "anthropic"],
                   ["llama", "consolidate"], ["codex", "consolidate"],
                   ["anthropic", "consolidate"], ["consolidate", "human_approval"],
                   ["human_approval", "end"]]},
        {"id": "software-engineering-pipeline",
         "nodes": ["start", "spec", "codegen", "build", "test", "fix?", "gate", "end"],
         "edges": [["start", "spec"], ["spec", "codegen"], ["codegen", "build"],
                   ["build", "test"], ["test", "fix?"], ["fix?", "codegen"],
                   ["fix?", "gate"], ["gate", "end"]]},
        {"id": "full-stack-pipeline",
         "nodes": ["start", "spec", "be·gen", "be·gate", "fe·gen", "fe·gate", "gate", "end"],
         "edges": [["start", "spec"], ["spec", "be·gen"], ["be·gen", "be·gate"],
                   ["be·gate", "be·gen"], ["be·gate", "fe·gen"], ["fe·gen", "fe·gate"],
                   ["fe·gate", "fe·gen"], ["fe·gate", "gate"], ["gate", "end"]]},
        {"id": "debate",
         "nodes": ["start", "propose", "rebut", "arbiter", "human_approval", "end"],
         "edges": [["start", "propose"], ["propose", "rebut"], ["rebut", "arbiter"],
                   ["arbiter", "propose"], ["arbiter", "human_approval"],
                   ["human_approval", "end"]]},
        {"id": "decomposition",
         "nodes": ["start", "plan", "worker·1", "worker·2", "worker·3", "aggregate", "end"],
         "edges": [["start", "plan"], ["plan", "worker·1"], ["plan", "worker·2"],
                   ["plan", "worker·3"], ["worker·1", "aggregate"], ["worker·2", "aggregate"],
                   ["worker·3", "aggregate"], ["aggregate", "end"]]},
    ]
