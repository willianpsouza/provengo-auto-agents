"""project-change workflow (§C1, close the loop): propose a real code change to an existing
project WITHOUT touching its repo. The project is cloned (offline, --no-hardlinks) into a writable
workspace on a new branch; the agent edits the clone; a Go project is built/tested in the sandbox;
the change is committed and a unified diff is persisted as an artifact for human review.

Landing is a separate, explicit, human-triggered step (B2): see provengo.api land-change, which
fetches the proposed branch into the real repo as a LOCAL ref only — no push, no checkout, no merge.
Honest gate (§30): status is COMPLETED only if a diff was produced and, for a Go project, build+test
pass; otherwise FAILED with the evidence persisted.
"""
from __future__ import annotations

from typing import Any

from provengo.engine.state import DataSensitivity, new_execution_state
from provengo.observability import metrics
from provengo.observability.logging import get_logger
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.agent_runtime import bridge_client
from provengo.providers.base import AgentTaskRequest, ChatMessage, ChatRequest
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings
from provengo.tools.artifacts import ArtifactStore

log = get_logger("project-change")

_NOT_RUN = {"ok": False, "stdout": "", "stderr": "not run"}


def workspace_for(execution_id: str) -> str:
    return f"change-{execution_id[:8]}"


def branch_for(execution_id: str) -> str:
    return f"paa/{execution_id[:8]}"


async def _spec(settings: Settings, requirement: str, stack_hint: str) -> str:
    gw = build_default_gateway(settings)
    provider = gw.model_provider("llama")
    resp = await provider.chat(ChatRequest(
        model=settings.llama_default_model,
        messages=[
            ChatMessage(role="system", content=(
                "You are a software architect. Given an existing project and a change request, "
                "output a short, concrete plan: which files to touch and the minimal edits. "
                f"Project stack: {stack_hint or 'unknown'}.")),
            ChatMessage(role="user", content=requirement),
        ],
        temperature=0.1, timeout_seconds=300))
    return resp.text


def _change_prompt(requirement: str, spec: str, stack_hint: str) -> str:
    return (
        "You are working INSIDE an existing project checked out in the current directory. "
        "Make the minimal, idiomatic change that satisfies the request. Match the project's "
        "existing style and structure. Do not reformat unrelated files. Do not add license "
        f"headers. Project stack: {stack_hint or 'unknown'}.\n\n"
        f"Change request:\n{requirement}\n\nPlan:\n{spec}\n\nMake the edits now."
    )


async def _build_test(client: Any, workspace: str) -> tuple[dict, dict]:
    await client.sandbox(["go", "mod", "tidy"], workspace, timeout=300)
    b = await client.sandbox(["go", "build", "./..."], workspace, timeout=300)
    t = dict(_NOT_RUN, stderr="skipped (build failed)")
    if b.get("ok"):
        t = await client.sandbox(["go", "test", "./...", "-count=1"], workspace, timeout=420)
    return b, t


async def run_project_change(
    settings: Settings, project_id: str, project_name: str, requirement: str,
    *, languages: list[str] | None = None, runtime: str = "codex",
) -> dict[str, Any]:
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    store = ArtifactStore(settings.database_url)
    init = new_execution_state("project-change", requirement, sensitivity=DataSensitivity.INTERNAL)
    exec_id = init["execution_id"]
    workspace, branch = workspace_for(exec_id), branch_for(exec_id)
    stack_hint = ", ".join(languages or [])
    is_go = "Go" in (languages or [])

    await exe_repo.record_start(settings.database_url, init)
    await exe_repo.set_execution_project(settings.database_url, exec_id, project_id)
    metrics.active_executions.inc()
    artifacts: list[dict[str, str]] = []
    build = test = dict(_NOT_RUN)
    changed = False
    gate = "not run"
    cd: dict[str, Any] = {}
    try:
        clone = await client.clone_project(project_name, workspace, branch)
        base_sha = clone["base_sha"]
        # `go build ./...` can't verify a multi-module go.work project generically; don't fake a
        # gate on it. The diff is still produced for human review (B1) and landing (B2).
        run_gate = is_go and not clone.get("has_go_work")
        await exe_repo.record_event(settings.database_url, exec_id, "clone.done",
                                    status=clone.get("base_branch"))

        spec = await _spec(settings, requirement, stack_hint)
        ref = await store.put(exec_id, "spec", "SPEC.md", spec)
        artifacts.append({"kind": "spec", "id": ref.id})

        log.info("project_change.codegen", workspace=workspace, project=project_name)
        await client.run(runtime, AgentTaskRequest(
            prompt=_change_prompt(requirement, spec, stack_hint),
            workspace=workspace, write=True, timeout_seconds=900))
        await exe_repo.record_event(settings.database_url, exec_id, "codegen.done",
                                    provider_id=runtime)

        gate = ("not verified (go.work multi-module)" if is_go else "not run (non-Go project)")
        if run_gate:
            build, test = await _build_test(client, workspace)
            gate = f"build={build.get('ok')} test={test.get('ok')}"
            for name, content, kind in [
                ("BUILD.log", f"ok={build.get('ok')}\n{build.get('stderr', '')}", "build"),
                ("TEST.log", f"ok={test.get('ok')}\n{test.get('stdout', '')}\n"
                             f"{test.get('stderr', '')}", "test")]:
                r = await store.put(exec_id, kind, name, content)
                artifacts.append({"kind": kind, "id": r.id})

        cd = await client.commit_diff(workspace, f"PAA: {requirement[:72]}", base_sha)
        changed = bool(cd.get("changed"))
        diff = cd.get("diff") or ""
        r = await store.put(exec_id, "diff", "CHANGE.diff", diff or "(no changes produced)")
        artifacts.append({"kind": "diff", "id": r.id})
        await exe_repo.record_event(settings.database_url, exec_id, "diff.ready",
                                    status=f"changed={changed} {gate}")

        ok = changed and (not run_gate or (build.get("ok") and test.get("ok")))
        init["status"] = "COMPLETED" if ok else "FAILED"
    finally:
        metrics.active_executions.dec()

    await exe_repo.record_finish(settings.database_url, init)
    metrics.executions_total.labels("project-change", init["status"]).inc()
    return {
        "execution_id": exec_id, "status": init["status"], "project_id": project_id,
        "workspace": workspace, "branch": branch, "changed": changed, "gate": gate,
        "is_go": is_go, "build_ok": bool(build.get("ok")), "test_ok": bool(test.get("ok")),
        "files": cd.get("files", []) if changed else [], "artifacts": artifacts,
    }
