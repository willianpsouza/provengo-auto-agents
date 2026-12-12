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
