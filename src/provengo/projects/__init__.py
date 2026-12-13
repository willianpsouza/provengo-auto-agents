"""Projects feature: register local host directories and onboard them.

A project lives on the host under the agent-bridge PROJECTS_ROOT. Onboarding runs a
subscription agent runtime (codex or claude) read-only with the project as its working
directory; it investigates the code and returns a capability profile describing how the
platform can interact with the project. The investigation stays on the host — no project
source is transmitted externally.
"""
from __future__ import annotations

import json
from typing import Any

from provengo import virtue_tree as vt
from provengo.observability.logging import get_logger
from provengo.persistence.repositories import project_facts as facts_repo
from provengo.persistence.repositories import projects as repo
from provengo.persistence.repositories import virtue_tree as vt_repo
from provengo.providers.agent_runtime import bridge_client
from provengo.settings import Settings

log = get_logger("projects")

# Language tech tokens (from the `tech` probe) → display names.
_LANG_TECHS = {"go": "Go", "python": "Python", "rust": "Rust", "java": "Java",
               "node": "TypeScript/JavaScript", "dart": "Dart"}
# Library-name substrings (subpath prefix stripped) → framework display name.
_FRAMEWORK_MARKERS = {
    "next": "Next.js", "react": "React", "@angular/core": "Angular", "vue": "Vue",
    "svelte": "Svelte", "tailwindcss": "TailwindCSS", "zustand": "Zustand",
    "fastapi": "FastAPI", "django": "Django", "flask": "Flask", "starlette": "Starlette",
    "langgraph": "LangGraph", "express": "Express", "@nestjs/core": "NestJS",
    "github.com/go-chi/chi": "chi", "github.com/gin-gonic/gin": "Gin",
    "github.com/labstack/echo": "Echo", "github.com/gofiber/fiber": "Fiber",
    "spring-boot": "Spring Boot", "actix-web": "Actix",
}
# First matching test framework (from the `tests` probe) → (build_cmd, test_cmd).
_CMDS_BY_TEST_FW = {
    "go test": ("go build ./...", "go test ./..."),
    "pytest": (None, "pytest"),
    "jest/vitest": ("npm run build", "npm test"),
    "cargo test": ("cargo build", "cargo test"),
}
_CMDS_BY_LANG = {
    "go": ("go build ./...", "go test ./..."),
    "node": ("npm run build", "npm test"),
    "python": (None, "pytest"),
    "rust": ("cargo build", "cargo test"),
    "java": ("mvn -q -DskipTests package", "mvn test"),
}


def profile_from_facts(facts: dict[str, Any]) -> dict[str, Any]:
    """Derive a capability profile from investigator facts ({kind: data}) — cheap, no agent run.
    Heuristic defaults the onboarding agent would refine; good enough for stack-aware routing."""
    techs = (facts.get("tech") or {}).get("technologies") or []
    libs = (facts.get("libs") or {}).get("libraries") or []
    test_fws = (((facts.get("tests") or {}).get("tests")) or {}).get("frameworks") or []

    languages = [_LANG_TECHS[t] for t in techs if t in _LANG_TECHS]

    frameworks: list[str] = []
    bare = [ln.split(": ", 1)[-1] for ln in libs]  # strip "subdir: " prefix
    for marker, display in _FRAMEWORK_MARKERS.items():
        if display not in frameworks and any(marker in b for b in bare):
            frameworks.append(display)

    build_cmd = test_cmd = None
    for fw in test_fws:
        if fw in _CMDS_BY_TEST_FW:
            build_cmd, test_cmd = _CMDS_BY_TEST_FW[fw]
            break
    if test_cmd is None:
        for lang in ("go", "node", "python", "rust", "java"):
            if lang in techs:
                build_cmd, test_cmd = _CMDS_BY_LANG[lang]
                break

    return {
        "languages": languages,
        "frameworks": sorted(frameworks),
        "build_cmd": build_cmd,
        "test_cmd": test_cmd,
        "summary": (facts.get("readme") or {}).get("description") or None,
        "derived_from": "facts",
    }

_PROFILE_KEYS = ("languages", "frameworks", "build_cmd", "test_cmd", "entrypoints",
                 "summary", "how_paa_can_help", "key_files")


def _prompt(name: str, scan: dict[str, Any]) -> str:
    markers = [m for m, present in (scan.get("markers") or {}).items() if present]
    return (
        f"You are an onboarding agent. Investigate the project in the current directory "
        f"('{name}'). Detected markers: {markers}. Top dirs: {scan.get('top_dirs')}. "
        f"File extensions: {scan.get('ext_counts')}.\n\n"
        "Read the key files (README, build/manifest files, main entrypoints) to understand "
        "the project. Then return ONLY a single JSON object, no prose, with keys: "
        '"languages" (array), "frameworks" (array), "build_cmd" (string or null), '
        '"test_cmd" (string or null), "entrypoints" (array of file paths), '
        '"summary" (2-3 sentences), "key_files" (array of important paths), '
        '"how_paa_can_help" (array of concrete ways this platform — code generation, '
        "multi-provider review council, build/test gating — could work on THIS project)."
    )


def _parse_profile(text: str) -> dict[str, Any]:
    try:
        start = text.index("{")
        end = text.rindex("}") + 1
        obj = json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return {"summary": text[:1000], "parse_error": True}
    return {k: obj.get(k) for k in _PROFILE_KEYS if k in obj} | {
        "raw_keys": list(obj.keys())}


async def candidates(settings: Settings) -> dict[str, Any]:
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    return await client.list_projects()


async def scaffold(settings: Settings, name: str, stack: str = "empty") -> dict[str, Any]:
    """Create a brand-new project directory on the host (via the bridge, confined to the root)."""
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    return await client.scaffold_project(name, stack)


async def scan(settings: Settings, name: str) -> dict[str, Any]:
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    return await client.scan_project(name)


async def runtime(settings: Settings, name: str) -> dict[str, Any]:
    """Live technologies + docker compose status + README description (read-only)."""
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    return await client.project_runtime(name)


async def onboard(settings: Settings, project_id: str, path: str,
                  runtime: str = "codex") -> dict[str, Any]:
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    await repo.set_status(settings.database_url, project_id, "onboarding")
    try:
        scan_out = await client.scan_project(path)
        out = await client.run_on_project(runtime, _prompt(path, scan_out), path, timeout=420)
        if not out.get("ok"):
            await repo.set_status(settings.database_url, project_id, "error")
            return {"ok": False, "error": out.get("error") or "onboarding run failed"}
        profile = _parse_profile(out.get("text", ""))
        profile["scan"] = scan_out
        profile["usage"] = out.get("usage")
        await repo.save_onboarding(settings.database_url, project_id, profile, runtime)
        # Virtue Tree: import the project's existing virtue-tree.json if it has one (real
        # decision history), else seed a fresh tree from the detected faces + stack.
        imported = False
        try:
            art = await client.project_virtue_artifact(path)
        except Exception:  # noqa: BLE001 — artifact is optional; fall back to a seed
            art = {"present": False}
        if art.get("present") and isinstance(art.get("tree"), dict):
            tree = vt.import_external(art["tree"])
            imported = True
            faces = [b["face"] for b in tree["branches"]["items"]]
        else:
            faces, roots = vt.faces_and_roots(profile)
            tree = vt.init_from_faces(faces, roots)
        await vt_repo.upsert_tree(settings.database_url, project_id, tree)
        log.info("project.onboarded", project_id=project_id, runtime=runtime,
                 faces=len(faces), tree_imported=imported)
        return {"ok": True, "profile": profile, "virtue_tree_seeded": len(faces),
                "virtue_tree_imported": imported}
    except Exception as exc:  # noqa: BLE001
        await repo.set_status(settings.database_url, project_id, "error")
        log.error("project.onboard.failed", error=f"{type(exc).__name__}: {exc}")
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


async def import_existing_tree(settings: Settings, name: str) -> dict[str, Any]:
    """Light onboarding for a project that already carries a virtue-tree.json (real
    decision history): register it (idempotent) and import its tree through the PAA
    model + recompute — no agent run. Skips projects without an artifact."""
    client = bridge_client(settings.agent_bridge_url, settings.agent_bridge_token)
    try:
        art = await client.project_virtue_artifact(name)
    except Exception as exc:  # noqa: BLE001 — bridge hiccup on one project isn't fatal
        return {"ok": False, "present": False, "error": type(exc).__name__}
    if not (art.get("present") and isinstance(art.get("tree"), dict)):
        return {"ok": False, "present": False}
    tree = vt.import_external(art["tree"])
    proj = await repo.create_project(settings.database_url, name, name)
    await vt_repo.upsert_tree(settings.database_url, proj["id"], tree)
    await repo.set_status(settings.database_url, proj["id"], "onboarded")
    # Capability profile from investigator facts (cheap, no agent) so languages/frameworks/
    # build+test commands are populated for stack-aware routing — not left empty like before.
    facts = await facts_repo.facts_for_name(settings.database_url, name)
    cap = profile_from_facts(facts) if facts else {}
    if facts:
        await repo.save_capability(settings.database_url, proj["id"], cap)
    faces = len({b["face"] for b in tree["branches"]["items"]})
    log.info("project.tree_imported", name=name, project_id=proj["id"], faces=faces,
             languages=cap.get("languages"), frameworks=cap.get("frameworks"))
    return {"ok": True, "present": True, "project_id": proj["id"], "faces": faces,
            "capability": cap}
