"""Versioned, repository-owned CrewAI agent and task YAML definitions."""

from __future__ import annotations

import hashlib
from functools import lru_cache
from importlib.resources import files

import yaml
from pydantic import BaseModel, ConfigDict

from analysis.evidence import ROLES, Role


class AgentTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    role: str
    goal: str
    backstory: str


class TaskTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    description: str
    expected_output: str


class PromptDefinitions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    agents: dict[Role, AgentTemplate]
    tasks: dict[Role, TaskTemplate]


@lru_cache(maxsize=1)
def _load() -> tuple[PromptDefinitions, str]:
    content = files("analysis").joinpath("crews.yaml").read_bytes()
    definitions = PromptDefinitions.model_validate(yaml.safe_load(content))
    if set(definitions.agents) != set(ROLES) or set(definitions.tasks) != set(ROLES):
        raise ValueError("invalid analysis crew configuration")
    return definitions, hashlib.sha256(content).hexdigest()


def prompt_definitions() -> PromptDefinitions:
    return _load()[0]


def prompt_version() -> str:
    return _load()[1]
