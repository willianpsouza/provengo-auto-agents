"""Configuration-driven skill registry (process skills for agents).

Mirrors the agent registry: load `skills/<id>/skill.yaml` + `skill.md`, validate, register.
A skill is reusable *process* discipline (how to work: brainstorm, plan, TDD, debug, verify),
composed into an agent's system prompt when the agent declares it. Adding a skill must not
require engine changes.

The seeded skills are distilled from the Superpowers plugin (github.com/obra/superpowers,
recorded in each skill's `source`); the pattern — a composable skill library loaded on demand —
is what PAA adopts.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class SkillDefinition(BaseModel):
    id: str
    name: str
    version: str = "1.0.0"
    enabled: bool = True
    description: str = ""
    when_to_use: str = ""
    phase: str = ""  # optional: brainstorm | plan | build | debug | verify
    source: str = ""  # attribution (e.g. the plugin a skill was distilled from)
    body: str = "skill.md"  # body filename
    body_text: str = ""  # resolved from body file


class SkillRegistry:
    def __init__(self, skills_dir: Path) -> None:
        self._dir = skills_dir
        self._skills: dict[str, SkillDefinition] = {}

    def load(self) -> None:
        self._skills.clear()
        for cfg in sorted(self._dir.glob("*/skill.yaml")):
            raw = yaml.safe_load(cfg.read_text()) or {}
            definition = SkillDefinition.model_validate(raw)  # validate before register
            body_path = cfg.parent / definition.body
            if body_path.exists():
                definition.body_text = body_path.read_text()
            self._skills[definition.id] = definition

    def get(self, skill_id: str) -> SkillDefinition:
        return self._skills[skill_id]

    def find(self, skill_id: str) -> SkillDefinition | None:
        return self._skills.get(skill_id)

    def list(self) -> list[SkillDefinition]:
        return list(self._skills.values())

    def enabled(self) -> list[SkillDefinition]:
        return [s for s in self._skills.values() if s.enabled]


def load_skills(skills_dir: str = "skills") -> SkillRegistry:
    reg = SkillRegistry(Path(skills_dir))
    reg.load()
    return reg


def compose_system_prompt(system_prompt: str, skill_ids: list[str],
                          skills: SkillRegistry) -> str:
    """Append the bodies of the named, enabled skills to an agent's system prompt."""
    blocks: list[str] = []
    for sid in skill_ids:
        sk = skills.find(sid)
        if sk and sk.enabled and sk.body_text.strip():
            blocks.append(f"### Skill: {sk.name}\n\n{sk.body_text.strip()}")
    if not blocks:
        return system_prompt
    joined = "\n\n".join(blocks)
    return (f"{system_prompt}\n\n"
            "## Process skills — follow these while you work\n\n"
            f"{joined}")
