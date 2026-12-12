"""Virtue Tree v2.1 — decision-health model (from PromptEngineer, enforced by the engine).

Pure, testable functions over a tree document (schema v2.0.0). The engine seeds a tree from a
project's onboarding faces, then records steps (runs) as fruits/rotten and recomputes branch
health. See docs/PRACTICES_FROM_PROMPTENGINEER.md.

v2.1 health (calibrated by target):
    peso_efetivo(fruit) = weight * quality * resilience        (quality/resilience default 1.0)
    valor  = sum(peso_efetivo of fruits on the face)
    dreno  = |sum(rotten weights on the face)| + code_debt
    health = valor / (valor + dreno)        (valor==dreno==0 -> 0.50 neutral)
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

SEED_WEIGHT = 0.01
_LAYERS = ("seeds", "roots", "trunk", "branches", "flowers", "healthy_fruits",
           "rotten_fruits", "dead_branches", "fallen_leaves")


def _now() -> str:
    return datetime.now(UTC).isoformat()


# ---- seasons / phases (executable formulas) --------------------------------------------

def cycle_length(modules: int) -> int:
    return max(5, 20 - modules)


def maturity(total_steps: int) -> float:
    return min(1.0, total_steps / 60)


def phase(total_steps: int) -> str:
    if total_steps < 15:
        return "seedling"
    if total_steps < 40:
        return "plant"
    return "tree"


def suggested_season(total_steps: int) -> str:
    """Recommendation only (the human decides). Early = spring; mature = winter-heavy."""
    m = maturity(total_steps)
    if m < 0.33:
        return "spring"
    if m < 0.66:
        return "summer"
    if m < 0.90:
        return "autumn"
    return "winter"


def growth_block(total_steps: int, total_modules: int) -> dict[str, Any]:
    cyc = cycle_length(total_modules)
    return {
        "phase": phase(total_steps),
        "total_steps": total_steps,
        "total_modules": total_modules,
        "cycle_length": cyc,
        "current_season": suggested_season(total_steps),
        "next_winter_at": (total_steps // cyc + 1) * cyc,
        "maturity": round(maturity(total_steps), 3),
    }


# ---- scoring ---------------------------------------------------------------------------

def _effective(fruit: dict[str, Any]) -> float:
    q = fruit.get("quality", 1.0)
    r = fruit.get("resilience", 1.0)
    return float(fruit.get("weight", 0.0)) * float(q) * float(r)


def branch_health(tree: dict[str, Any], face: str) -> float:
    fruits = [f for f in tree.get("healthy_fruits", {}).get("items", []) if f.get("face") == face]
    rotten = [r for r in tree.get("rotten_fruits", {}).get("items", []) if r.get("face") == face]
    valor = sum(_effective(f) for f in fruits)
    dreno = sum(abs(float(r.get("weight", 0.0))) for r in rotten)
    if valor == 0 and dreno == 0:
        return 0.50
    return round(valor / (valor + dreno), 3)


THRESHOLDS_BY_SEASON = {
    "spring": {"proceed": 0.50},
    "summer": {"proceed": 0.85, "alert": 0.70, "block": 0.0},
    "autumn": {"proceed": 0.85, "alert": 0.70, "block": 0.0},
    "winter": {"proceed": 0.85, "resolve": 0.70, "must_resolve": 0.50, "block_all": 0.0},
}


def entry_assessment(tree: dict[str, Any], face: str) -> dict[str, Any]:
    """Princípio Zero: health-at-entry. Returns risk + recommended action for a face."""
    health = branch_health(tree, face)
    season = tree.get("growth", {}).get("current_season", "spring")
    if health >= 0.85:
        risk, action = "low", "proceed"
    elif health >= 0.70:
        risk, action = "moderate", ("proceed" if season in ("spring",) else "alert")
    elif health >= 0.50:
        risk = "high"
        action = "alert" if season == "spring" else "block_features"
    else:
        risk = "critical"
        action = "alert" if season == "spring" else "block_all"
    return {"face": face, "health": health, "season": season, "risk": risk,
            "recommended_action": action}


# ---- construction / mutation -----------------------------------------------------------

def new_tree(total_modules: int = 0, total_steps: int = 0) -> dict[str, Any]:
    descr = {
        "seeds": "Enabling decisions (~0.01). Become roots or stay seeds; no fruit -> remove",
        "roots": "Foundation, never changed (weight 1.0)",
        "trunk": "Conventions consolidated over 10+ steps (0.60-1.0)",
        "branches": "Faces of the project. Health = value/(value+drain)",
        "flowers": "WIP (0.05). Must become fruit within 1 cycle or falls",
        "healthy_fruits": "Working features (0.10-0.50). The only real weight",
        "rotten_fruits": "Recent debt (<10 steps), negative weight",
        "dead_branches": "Backlog/debt idle 10+ steps (weight 0) -> PODADOS",
        "fallen_leaves": "Replaced decisions (weight 0, history)",
    }
    tree: dict[str, Any] = {
        "version": "2.0.0",
        "generated_at": _now(),
        "growth": growth_block(total_steps, total_modules),
    }
    for layer in _LAYERS:
        tree[layer] = {"description": descr.get(layer, ""), "items": []}
    tree["scoring"] = {
        "formula": "branch_health = sum(fruit*quality*resilience)/(that + abs(sum(rotten)))",
        "special_case": "if fruits = 0 and rotten = 0 -> health = 0.50 (neutral)",
        "seed_weight": SEED_WEIGHT,
        "thresholds": {"low_risk": ">= 0.85", "moderate_risk": "0.70 - 0.84",
                       "high_risk": "0.50 - 0.69", "critical": "< 0.50"},
        "by_face": {},
    }
    return tree


def init_from_faces(faces: list[str], roots: list[str] | None = None,
                    total_steps: int = 0) -> dict[str, Any]:
    """Seed a tree from onboarding: one branch per detected face; roots from the stack."""
    tree = new_tree(total_modules=len(faces), total_steps=total_steps)
    for face in faces:
        tree["branches"]["items"].append({
            "id": f"B-{face.upper()}", "face": face.upper(), "health": 0.50,
            "fruit_count": 0, "rotten_count": 0, "assessment": "neutral — no fruits yet"})
    for i, r in enumerate(roots or [], 1):
        tree["roots"]["items"].append({
            "id": f"R-{i:03d}", "decision": r, "origin": "0000", "survived_steps": 0,
            "face": "FOUNDATION", "weight": 1.0})
    return recompute(tree)


def faces_and_roots(profile: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Derive seed faces + roots from an onboarding profile.

    Baseline faces = the 5 pillars (quality language, always apply) + project-specific
    (BACKEND always; FRONTEND when a web/UI framework is detected). Roots = the stack.
    """
    faces = ["TESTS", "ARCHITECTURE", "OPERATION", "DELIVERY", "GOVERNANCE", "BACKEND"]
    frameworks = [str(f).lower() for f in (profile.get("frameworks") or [])]
    langs = [str(x) for x in (profile.get("languages") or [])]
    if any(k in " ".join(frameworks + [str(profile.get("summary", "")).lower()])
           for k in ("react", "next", "vue", "angular", "svelte", "frontend", "ui")):
        faces.append("FRONTEND")
    roots = langs + [str(f) for f in (profile.get("frameworks") or [])]
    if profile.get("build_cmd"):
        roots.append(f"build: {profile['build_cmd']}")
    return faces, roots


def add_fruit(tree: dict[str, Any], face: str, decision: str, origin: str,
              weight: float = 0.20, quality: float = 1.0, resilience: float = 1.0) -> dict:
    items = tree["healthy_fruits"]["items"]
    fid = f"F-{len(items) + 1:03d}"
    items.append({"id": fid, "decision": decision, "origin": origin, "age_steps": 0,
                  "weight": weight, "quality": quality, "resilience": resilience,
                  "face": face.upper()})
    return tree


def add_rotten(tree: dict[str, Any], face: str, description: str, origin: str,
               severity: str = "medium", weight: float = -0.30, ref: str = "") -> dict:
    items = tree["rotten_fruits"]["items"]
    rid = f"ROT-{len(items) + 1:03d}"
    items.append({"id": rid, "ref": ref, "description": description, "severity": severity,
                  "weight": weight, "face": face.upper(), "discovered": origin, "age_steps": 0})
    return tree


def apply_coverage(tree: dict[str, Any], coverage_pct: float,
                   face: str = "TESTS", origin: str = "coverage-report") -> dict[str, Any]:
    """Wire a MEASURED line-coverage % into the tree as evidence on the TESTS face.

    Coverage becomes one healthy fruit (weight = fraction) balanced by one rotten atom
    (weight = uncovered fraction), so branch_health(TESTS) == the coverage fraction — the
    measured-health signal the heuristic seed lacked. Idempotent: re-applying replaces the
    prior coverage-derived atoms instead of stacking them.
    """
    frac = max(0.0, min(1.0, float(coverage_pct) / 100.0))
    face = face.upper()
    hf = tree.setdefault("healthy_fruits", {}).setdefault("items", [])
    rf = tree.setdefault("rotten_fruits", {}).setdefault("items", [])
    tree["healthy_fruits"]["items"] = [f for f in hf if f.get("origin") != origin]
    tree["rotten_fruits"]["items"] = [r for r in rf if r.get("discovered") != origin]
    faces = {b["face"] for b in tree.setdefault("branches", {}).setdefault("items", [])}
    if face not in faces:
        tree["branches"]["items"].append({"id": f"B-{face}", "face": face, "health": 0.50,
                                          "fruit_count": 0, "rotten_count": 0, "assessment": ""})
    if frac > 0:
        add_fruit(tree, face, f"Line coverage {coverage_pct:.1f}%", origin=origin,
                  weight=round(frac, 4), quality=1.0, resilience=1.0)
    gap = round(1.0 - frac, 4)
    if gap > 0:
        add_rotten(tree, face, f"Uncovered lines ({gap * 100:.1f}%)", origin=origin,
                   severity="medium", weight=gap)
    for b in tree["branches"]["items"]:
        if b["face"] == face:
            b["assessment"] = f"line coverage {coverage_pct:.1f}%"
    tree.setdefault("coverage", {})["line_pct"] = round(float(coverage_pct), 1)
    return recompute(tree)


def recompute(tree: dict[str, Any]) -> dict[str, Any]:
    """Recompute every branch's health + the growth block + the by_face summary."""
    by_face: dict[str, float] = {}
    fruits = tree["healthy_fruits"]["items"]
    rotten = tree["rotten_fruits"]["items"]
    for b in tree.get("branches", {}).get("items", []):
        face = b["face"]
        fc = sum(1 for f in fruits if f.get("face") == face)
        rc = sum(1 for r in rotten if r.get("face") == face)
        b["health"] = branch_health(tree, face)
        b["fruit_count"] = fc
        b["rotten_count"] = rc
        if not b.get("assessment"):  # keep an imported external assessment if present
            b["assessment"] = ("neutral — no fruits yet" if fc == 0 and rc == 0
                               else f"{fc} fruits / {rc} rotten")
        by_face[face] = b["health"]
    steps = tree.get("growth", {}).get("total_steps", 0)
    modules = len(tree.get("branches", {}).get("items", []))
    tree["growth"] = growth_block(steps, modules)
    tree.setdefault("scoring", {})["by_face"] = by_face
    tree["generated_at"] = _now()
    return tree


def _ext_items(raw: dict[str, Any], *keys: str) -> list[dict[str, Any]]:
    """Read a layer from an external artifact, tolerating {items:[...]} or a bare list."""
    for k in keys:
        v = raw.get(k)
        if isinstance(v, dict) and isinstance(v.get("items"), list):
            return v["items"]
        if isinstance(v, list):
            return v
    return []


def _digits(s: Any) -> int:
    """First integer found in a string (e.g. '48 steps' -> 48), else 0."""
    import re
    m = re.search(r"\d+", str(s or ""))
    return int(m.group()) if m else 0


def import_external(raw: dict[str, Any]) -> dict[str, Any]:
    """Import a virtue-tree.json produced by the external tool into the PAA v2.1 model.

    The external artifacts are the same methodology family (v2.x/v3.x): healthy-fruit and
    rotten atoms carry a face + weight (ProvengoONE uses base/q/r instead of weight). We map
    those atoms into PAA's layers, then recompute — so PAA's own engine reproduces each
    branch's health from real data. Step count is preserved (drives phase/season); health is
    measured, not copied, which is exactly what makes the import a validation of the model.
    """
    g = raw.get("growth") or raw.get("growth_state") or {}
    steps = int(g.get("total_steps") or _digits(g.get("phase_note")) or
                g.get("spring_steps", 0) + g.get("winter_steps", 0) or 0)
    tree = new_tree(total_modules=0, total_steps=steps)

    skip = {"ALL", "OVERALL", "TOTAL", "PROJECT"}
    faces: list[str] = []

    def face_of(x: dict[str, Any]) -> str:
        return str(x.get("face") or "BACKEND").upper()

    for hf in _ext_items(raw, "healthy_fruits", "fruits"):
        face = face_of(hf)
        if face in skip:
            continue
        weight = hf.get("base", hf.get("weight", 0.0))
        tree["healthy_fruits"]["items"].append({
            "id": hf.get("id"), "decision": hf.get("decision", ""),
            "origin": str(hf.get("origin", "0000")),
            "age_steps": hf.get("age_steps", hf.get("age_etapas", 0)),
            "weight": float(weight), "quality": float(hf.get("q", 1.0)),
            "resilience": float(hf.get("r", 1.0)), "face": face})
        if face not in faces:
            faces.append(face)

    for rf in _ext_items(raw, "rotten_fruits"):
        face = face_of(rf)
        if face in skip:
            continue
        tree["rotten_fruits"]["items"].append({
            "id": rf.get("id"), "ref": rf.get("ref", ""),
            "description": rf.get("description", rf.get("debt", "")),
            "severity": rf.get("severity", "medium"),
            "weight": float(rf.get("weight", -0.05)), "face": face,
            "discovered": str(rf.get("discovered", rf.get("origin", "0000"))),
            "age_steps": rf.get("age_steps", rf.get("age_etapas", 0))})
        if face not in faces:
            faces.append(face)

    ext_branches = {face_of(b): b for b in _ext_items(raw, "branches")
                    if b.get("face") and face_of(b) not in skip}
    for face in list(ext_branches) + [f for f in faces if f not in ext_branches]:
        b = ext_branches.get(face, {})
        tree["branches"]["items"].append({
            "id": f"B-{face}", "face": face, "health": 0.50,
            "fruit_count": 0, "rotten_count": 0,
            "assessment": b.get("assessment", ""),
            "ext_health": b.get("health")})

    for i, r in enumerate(_ext_items(raw, "roots"), 1):
        tree["roots"]["items"].append({
            "id": r.get("id", f"R-{i:03d}"),
            "decision": r.get("decision", r.get("name", "")),
            "origin": str(r.get("origin", "0000")),
            "survived_steps": r.get("survived_steps", 0),
            "face": str(r.get("face", "FOUNDATION")).upper(),
            "weight": float(r.get("weight", 1.0))})

    tree["version"] = "2.1.0"
    tree["imported"] = True
    tree["generated_from"] = raw.get("generated_from") or "external virtue-tree.json"
    return recompute(tree)


def record_step(tree: dict[str, Any], face: str, ok: bool, decision: str,
                origin: str) -> dict[str, Any]:
    """A finished run on a face: COMPLETED -> healthy fruit; otherwise a rotten fruit."""
    face = (face or "GENERAL").upper()
    # ensure the branch exists
    if not any(b["face"] == face for b in tree["branches"]["items"]):
        tree["branches"]["items"].append({"id": f"B-{face}", "face": face, "health": 0.50,
                                           "fruit_count": 0, "rotten_count": 0,
                                           "assessment": "neutral — no fruits yet"})
    if ok:
        add_fruit(tree, face, decision, origin)
    else:
        add_rotten(tree, face, decision, origin, severity="medium")
    g = tree.setdefault("growth", {})
    g["total_steps"] = g.get("total_steps", 0) + 1
    return recompute(tree)
