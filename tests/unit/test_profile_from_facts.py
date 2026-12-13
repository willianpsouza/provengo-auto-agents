"""Unit tests for projects.profile_from_facts — facts → capability profile (pure function)."""
from provengo.projects import profile_from_facts


def test_monorepo_go_and_next():
    facts = {
        "tech": {"technologies": ["go", "node", "docker", "postgres", "redis"]},
        "libs": {"libraries": [
            "backend: github.com/go-chi/chi/v5",
            "frontend: next", "frontend: react", "frontend: tailwindcss",
        ]},
        "tests": {"tests": {"frameworks": ["go test", "jest/vitest"], "has_tests": True}},
        "readme": {"description": "A platform."},
    }
    p = profile_from_facts(facts)
    assert "Go" in p["languages"]
    assert "TypeScript/JavaScript" in p["languages"]
    assert set(p["frameworks"]) >= {"Next.js", "React", "TailwindCSS", "chi"}
    # tests.frameworks drives commands; go test wins (first listed)
    assert p["build_cmd"] == "go build ./..."
    assert p["test_cmd"] == "go test ./..."
    assert p["summary"] == "A platform."
    assert p["derived_from"] == "facts"


def test_python_pyproject_fastapi():
    facts = {
        "tech": {"technologies": ["python", "postgres", "nats"]},
        "libs": {"libraries": ["fastapi", "langgraph", "psycopg"]},
        "tests": {"tests": {"frameworks": ["pytest"]}},
    }
    p = profile_from_facts(facts)
    assert p["languages"] == ["Python"]
    assert set(p["frameworks"]) >= {"FastAPI", "LangGraph"}
    assert p["build_cmd"] is None
    assert p["test_cmd"] == "pytest"
    assert p["summary"] is None


def test_cmd_falls_back_to_language_when_no_test_framework():
    facts = {"tech": {"technologies": ["rust"]}, "libs": {"libraries": []},
             "tests": {"tests": {"frameworks": []}}}
    p = profile_from_facts(facts)
    assert p["languages"] == ["Rust"]
    assert p["build_cmd"] == "cargo build"
    assert p["test_cmd"] == "cargo test"


def test_empty_facts_safe():
    p = profile_from_facts({})
    assert p["languages"] == []
    assert p["frameworks"] == []
    assert p["build_cmd"] is None and p["test_cmd"] is None


def test_infra_tech_is_not_a_framework_or_language():
    facts = {"tech": {"technologies": ["postgres", "redis", "caddy", "docker"]},
             "libs": {"libraries": []}, "tests": {"tests": {"frameworks": []}}}
    p = profile_from_facts(facts)
    assert p["languages"] == []
    assert p["frameworks"] == []
