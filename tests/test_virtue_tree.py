"""Unit tests for the Virtue Tree v2.1 model (pure functions)."""
from provengo import virtue_tree as vt


def test_neutral_health_when_empty():
    tree = vt.init_from_faces(["BACKEND"])
    assert vt.branch_health(tree, "BACKEND") == 0.50


def test_healthy_fruit_raises_health():
    tree = vt.init_from_faces(["BACKEND"])
    vt.add_fruit(tree, "BACKEND", "auth module", "0001", weight=0.30)
    assert vt.branch_health(tree, "BACKEND") == 1.0


def test_rotten_lowers_health():
    tree = vt.init_from_faces(["BACKEND"])
    vt.add_fruit(tree, "BACKEND", "auth", "0001", weight=0.30)
    vt.add_rotten(tree, "BACKEND", "no tests", "0002", weight=-0.30)
    # 0.30 / (0.30 + 0.30) = 0.5
    assert vt.branch_health(tree, "BACKEND") == 0.5


def test_quality_resilience_multiplier():
    tree = vt.init_from_faces(["BACKEND"])
    # effective = 0.40 * 0.5 (quality) * 1.0 = 0.20; drain 0 -> still 1.0 (no rotten)
    vt.add_fruit(tree, "BACKEND", "feat", "0001", weight=0.40, quality=0.5)
    vt.add_rotten(tree, "BACKEND", "debt", "0002", weight=-0.20)
    # 0.20 / (0.20 + 0.20) = 0.5
    assert vt.branch_health(tree, "BACKEND") == 0.5


def test_seasons_formula():
    assert vt.cycle_length(0) == 20
    assert vt.cycle_length(15) == 5
    assert vt.cycle_length(100) == 5          # floor
    assert vt.maturity(30) == 0.5
    assert vt.maturity(120) == 1.0            # cap


def test_phase_bands():
    assert vt.phase(0) == "seedling"
    assert vt.phase(14) == "seedling"
    assert vt.phase(15) == "plant"
    assert vt.phase(39) == "plant"
    assert vt.phase(40) == "tree"


def test_record_step_fruit_and_rotten():
    tree = vt.init_from_faces(["BACKEND"])
    vt.record_step(tree, "BACKEND", ok=True, decision="shipped x", origin="aaaa")
    assert tree["growth"]["total_steps"] == 1
    assert len(tree["healthy_fruits"]["items"]) == 1
    vt.record_step(tree, "BACKEND", ok=False, decision="broke y", origin="bbbb")
    assert tree["growth"]["total_steps"] == 2
    assert len(tree["rotten_fruits"]["items"]) == 1


def test_entry_assessment_blocks_outside_spring():
    tree = vt.init_from_faces(["BACKEND"])
    vt.add_rotten(tree, "BACKEND", "big debt", "0001", weight=-0.50)
    tree["growth"]["current_season"] = "winter"
    a = vt.entry_assessment(tree, "BACKEND")
    assert a["risk"] == "critical"
    assert a["recommended_action"] == "block_all"


def test_seed_from_faces_creates_branches():
    faces = ["TESTS", "BACKEND"]
    tree = vt.init_from_faces(faces, roots=["Go", "build: go build ./..."])
    ids = {b["id"] for b in tree["branches"]["items"]}
    assert "B-TESTS" in ids and "B-BACKEND" in ids
    assert len(tree["roots"]["items"]) == 2


def test_import_external_maps_atoms_and_recomputes_health():
    """External artifact (base/q/r on ProvengoONE-style, or weight) -> PAA tree; health measured."""
    raw = {
        "growth": {"total_steps": 20},
        "branches": {"items": [
            {"face": "BACKEND", "health": 0.90, "assessment": "strong"},
            {"face": "ALL", "health": 0.80},  # rollup face must be dropped
        ]},
        "healthy_fruits": {"items": [
            {"id": "HF-1", "face": "BACKEND", "base": 0.30, "q": 1.0, "r": 1.0},
            {"id": "HF-2", "face": "BACKEND", "weight": 0.20},
        ]},
        "rotten_fruits": {"items": [
            {"id": "RF-1", "face": "BACKEND", "weight": -0.10, "debt": "td"},
        ]},
        "roots": {"items": [{"id": "R-1", "decision": "Go", "face": "ARCH", "weight": 1.0}]},
    }
    tree = vt.import_external(raw)
    faces = {b["face"] for b in tree["branches"]["items"]}
    assert "BACKEND" in faces and "ALL" not in faces
    assert len(tree["healthy_fruits"]["items"]) == 2
    assert len(tree["rotten_fruits"]["items"]) == 1
    backend = next(b for b in tree["branches"]["items"] if b["face"] == "BACKEND")
    # health = (0.30 + 0.20) / (0.50 + 0.10) = 0.833; measured by PAA, not copied
    assert backend["health"] == round(0.50 / 0.60, 3)
    assert backend["assessment"] == "strong"  # external assessment preserved
    assert tree["imported"] is True


def test_import_external_derives_steps_from_phase_note():
    raw = {"growth_state": {"phase_note": "48 steps"}, "healthy_fruits": {"items": []}}
    tree = vt.import_external(raw)
    assert tree["growth"]["total_steps"] == 48


def _tests_branch(tree):
    return next(b for b in tree["branches"]["items"] if b["face"] == "TESTS")


def test_apply_coverage_sets_tests_branch_health_to_fraction():
    tree = vt.init_from_faces(["TESTS", "BACKEND"])
    tree = vt.apply_coverage(tree, 30.1)
    assert _tests_branch(tree)["health"] == 0.301
    assert tree["coverage"]["line_pct"] == 30.1
    # other faces untouched
    backend = next(b for b in tree["branches"]["items"] if b["face"] == "BACKEND")
    assert backend["health"] == 0.50


def test_apply_coverage_is_idempotent():
    tree = vt.init_from_faces(["TESTS"])
    tree = vt.apply_coverage(tree, 30.0)
    tree = vt.apply_coverage(tree, 72.0)  # re-apply replaces, not stacks
    hf, rf = tree["healthy_fruits"]["items"], tree["rotten_fruits"]["items"]
    cov_fruits = [f for f in hf if f.get("origin") == "coverage-report"]
    cov_rot = [r for r in rf if r.get("discovered") == "coverage-report"]
    assert len(cov_fruits) == 1 and len(cov_rot) == 1
    assert _tests_branch(tree)["health"] == 0.72


def test_apply_coverage_full_has_no_drain():
    tree = vt.init_from_faces(["TESTS"])
    tree = vt.apply_coverage(tree, 100.0)
    assert _tests_branch(tree)["health"] == 1.0
    rf = tree["rotten_fruits"]["items"]
    assert [r for r in rf if r.get("discovered") == "coverage-report"] == []
