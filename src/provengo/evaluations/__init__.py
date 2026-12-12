"""Provider evaluation framework (§25).

Submits an EQUIVALENT engineering task to multiple authorized providers with the same
inputs and budget, grades results with DETERMINISTIC tools (host Go compile + test for
code tasks; schema validation for structured tasks), persists metrics to PostgreSQL, and
derives an evidence-based routing recommendation. No hardcoded provider rankings (§16).
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from provengo.observability.logging import get_logger
from provengo.providers.agent_runtime import bridge_client
from provengo.providers.base import AgentTaskRequest, ChatMessage, ChatRequest
from provengo.providers.gateway import ProviderGateway, build_default_gateway
from provengo.settings import Settings

log = get_logger("eval")
_WORKSPACES = Path("/app/workspaces")
_CODE_BLOCK = re.compile(r"```(?:go)?\s*\n(.*?)```", re.DOTALL)


@dataclass(frozen=True)
class EvalTask:
    id: str
    category: str
    kind: str            # "code_go" | "structured"
    prompt: str
    schema_keys: tuple[str, ...] = ()   # for structured tasks


GO_ADD_TASK = EvalTask(
    id="go-add",
    category="code-go",
    kind="code_go",
    prompt=(
        "Write a Go package `main` with: `func Add(a, b int) int` and a table-driven test "
        "`func TestAdd(t *testing.T)` using the testing package. Return EXACTLY two fenced "
        "```go code blocks: first the implementation file, second the _test.go file. "
        "No prose."
    ),
)

STRUCT_TASK = EvalTask(
    id="classify-json",
    category="structured",
    kind="structured",
    prompt=(
        "Classify this requirement's data sensitivity. Return ONLY a JSON object with keys "
        '"sensitivity" (one of PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED) and "reason". '
        "Requirement: 'Store customer payment card numbers for a billing service.'"
    ),
    schema_keys=("sensitivity", "reason"),
)

DEFAULT_TASKS = [GO_ADD_TASK, STRUCT_TASK]


async def _ask(gw: ProviderGateway, provider_id: str, prompt: str,
               settings: Settings) -> tuple[str, str, float, dict]:
    start = time.perf_counter()
    if gw.is_agent_runtime(provider_id):
        res = await gw.agent_provider(provider_id).run_task(
            AgentTaskRequest(prompt=prompt, timeout_seconds=300))
        return res.text, res.runtime, (time.perf_counter() - start) * 1000, res.usage.model_dump()
    prov = gw.model_provider(provider_id)
    model = settings.llama_default_model if provider_id == "llama" else ""
    resp = await prov.chat(ChatRequest(
        model=model, messages=[ChatMessage(role="user", content=prompt)],
        temperature=0.0, timeout_seconds=300))
    return resp.text, resp.model, (time.perf_counter() - start) * 1000, resp.usage.model_dump()


def _extract_blocks(text: str) -> list[str]:
    return [b.strip() for b in _CODE_BLOCK.findall(text)]


async def _grade_code_go(settings: Settings, provider_id: str, text: str) -> dict:
    blocks = _extract_blocks(text)
    ws = f"eval/go-add/{provider_id}"
    wsdir = _WORKSPACES / ws
    wsdir.mkdir(parents=True, exist_ok=True)
    for f in wsdir.glob("*.go"):
        f.unlink()
    if not blocks:
        return {"compiled": False, "tests_passed": False, "correctness": False,
                "detail": "no code block in response"}

    def _strip_pkg(code: str) -> str:
        return "\n".join(ln for ln in code.splitlines()
                         if not ln.strip().startswith("package "))

    # Sort blocks into test vs impl by presence of a Test function; merge each group so
    # provider formatting (1, 2 or N blocks) does not break grading.
    impl_parts = [b for b in blocks if "func Test" not in b]
    test_parts = [b for b in blocks if "func Test" in b]
    if not impl_parts and test_parts:   # everything in the test block
        impl_parts, test_parts = test_parts, []
    impl = "package main\n\n" + "\n\n".join(_strip_pkg(b) for b in impl_parts)
    (wsdir / "go.mod").write_text("module evalx\n\ngo 1.23\n")
    (wsdir / "main.go").write_text(impl)
    test = ""
    if test_parts:
        test = "package main\n\n" + "\n\n".join(_strip_pkg(b) for b in test_parts)
        (wsdir / "main_test.go").write_text(test)

    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    await client.sandbox(["go", "mod", "tidy"], ws, timeout=120)
    # `go vet` compiles the package without requiring func main (library + test style);
    # `go test` builds its own test main and runs the tests.
    vet = await client.sandbox(["go", "vet", "./..."], ws, timeout=180)
    test_res = {"ok": False, "stderr": "skipped (vet failed or no test)"}
    if vet.get("ok") and test:
        test_res = await client.sandbox(["go", "test", "./...", "-count=1"], ws, timeout=180)
    return {"compiled": bool(vet.get("ok")),
            "tests_passed": bool(test_res.get("ok")),
            "correctness": bool(vet.get("ok") and test_res.get("ok")),
            "detail": ((vet.get("stderr") or "") + (test_res.get("stderr") or ""))[-400:]}


def _grade_structured(text: str, keys: tuple[str, ...]) -> dict:
    try:
        start = text.index("{")
        obj = json.loads(text[start:text.rindex("}") + 1])
    except (ValueError, json.JSONDecodeError):
        return {"valid_json": False, "schema_ok": False, "correctness": False}
    schema_ok = all(k in obj for k in keys)
    return {"valid_json": True, "schema_ok": schema_ok, "correctness": schema_ok}


async def _record(settings: Settings, task: EvalTask, provider_id: str, model_id: str,
                  metrics: dict) -> None:
    async with await psycopg.AsyncConnection.connect(settings.database_url,
                                                     autocommit=True) as conn:
        await conn.execute(
            "INSERT INTO evaluations (task_category, provider_id, model_id, metrics) "
            "VALUES (%s,%s,%s,%s)",
            (task.category, provider_id, model_id, Jsonb(metrics)))


async def run_evaluation(settings: Settings, tasks: list[EvalTask] | None = None,
                         provider_ids: list[str] | None = None) -> dict[str, Any]:
    gw = build_default_gateway(settings)
    tasks = tasks or DEFAULT_TASKS
    provider_ids = provider_ids or [p.id for p in gw.list_providers()]
    rows: list[dict[str, Any]] = []
    for task in tasks:
        for pid in provider_ids:
            log.info("eval.run", task=task.id, provider=pid)
            try:
                text, model_id, latency, usage = await _ask(gw, pid, task.prompt, settings)
                if task.kind == "code_go":
                    graded = await _grade_code_go(settings, pid, text)
                else:
                    graded = _grade_structured(text, task.schema_keys)
            except Exception as exc:  # noqa: BLE001
                graded = {"correctness": False, "error": f"{type(exc).__name__}: {exc}"}
                model_id, latency, usage = pid, 0.0, {}
            metrics = {**graded, "latency_ms": round(latency, 1),
                       "tokens": usage.get("total_tokens")}
            await _record(settings, task, pid, model_id, metrics)
            rows.append({"task": task.id, "category": task.category, "provider": pid,
                         "model": model_id, **metrics})
    return {"results": rows, "routing_recommendation": _recommend(rows)}


def _recommend(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Evidence-based: per category, rank providers by correctness then latency."""
    by_cat: dict[str, list[dict]] = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r)
    rec: dict[str, Any] = {}
    for cat, rs in by_cat.items():
        ranked = sorted(rs, key=lambda r: (not r.get("correctness"),
                                           r.get("latency_ms") or 1e9))
        rec[cat] = {"preferred": ranked[0]["provider"],
                    "order": [r["provider"] for r in ranked]}
    return rec


async def aggregate(settings: Settings) -> list[dict[str, Any]]:
    """Comparison by provider + category from persisted results (§25)."""
    async with await psycopg.AsyncConnection.connect(settings.database_url,
                                                     autocommit=True) as conn:
        cur = await conn.execute(
            "SELECT task_category, provider_id, count(*) runs, "
            "avg((metrics->>'correctness')::boolean::int::float) correctness_rate, "
            "avg((metrics->>'latency_ms')::float) avg_latency_ms "
            "FROM evaluations GROUP BY task_category, provider_id "
            "ORDER BY task_category, correctness_rate DESC NULLS LAST, avg_latency_ms")
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in await cur.fetchall()]
