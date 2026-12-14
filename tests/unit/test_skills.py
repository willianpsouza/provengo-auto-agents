from pathlib import Path

from provengo.engine.orchestration import load_registry
from provengo.engine.skills import SkillRegistry, compose_system_prompt, load_skills
from provengo.settings import get_settings


def test_skill_registry_loads_seeds():
    reg = SkillRegistry(Path("skills"))
    reg.load()
    ids = {s.id for s in reg.list()}
    assert {"brainstorming", "writing-plans", "test-driven-development",
            "systematic-debugging", "verification-before-completion"} <= ids
    tdd = reg.get("test-driven-development")
    assert tdd.body_text  # skill.md loaded
    assert "NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST" in tdd.body_text


def test_find_missing_returns_none():
    reg = load_skills()
    assert reg.find("does-not-exist") is None


def test_compose_appends_declared_skills():
    skills = load_skills()
    base = "SYSTEM"
    composed = compose_system_prompt(
        base, ["brainstorming", "verification-before-completion"], skills)
    assert composed.startswith("SYSTEM")
    assert "Process skills" in composed
    assert "Brainstorming" in composed
    assert "NO COMPLETION CLAIMS" in composed


def test_compose_noop_without_skills():
    skills = load_skills()
    assert compose_system_prompt("SYSTEM", [], skills) == "SYSTEM"
    # unknown ids contribute nothing
    assert compose_system_prompt("SYSTEM", ["nope"], skills) == "SYSTEM"


def test_agent_prompt_gets_composed():
    reg = load_registry(get_settings())
    architect = reg.get("architect")
    assert architect.skills  # declares skills
    assert "Process skills" in architect.system_prompt
    # an agent that declares none is untouched
    backend = reg.get("backend")
    assert "Process skills" not in backend.system_prompt
