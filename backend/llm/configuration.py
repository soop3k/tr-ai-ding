"""Versioned operator routing settings; credential values never enter configuration."""

from __future__ import annotations

import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

_DEFAULT_PATH = Path(__file__).with_name("routes.yaml")
_CREDENTIAL_VARIABLES: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}
_Label = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,47}$")]
_Model = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}$")]
_Money = Annotated[
    Decimal, Field(ge=0, le=1_000_000, max_digits=19, decimal_places=12, allow_inf_nan=False)
]


class RouterConfigurationError(ValueError):
    """Invalid operator configuration; never contains values supplied in the file."""


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["openai", "anthropic", "gemini"]
    model: _Model
    pricing_version: _Label
    input_usd_per_million: _Money
    output_usd_per_million: _Money
    max_prompt_tokens: int = Field(default=8192, ge=256, le=65536, strict=True)
    max_output_tokens: int = Field(default=1024, ge=1, le=16384, strict=True)
    temperature: float = Field(default=0.0, ge=0, le=2, allow_inf_nan=False)
    timeout_seconds: float = Field(default=30.0, gt=0, le=120, allow_inf_nan=False)
    fallback: _Label | None = None

    @model_validator(mode="after")
    def check_pricing(self) -> Route:
        if not (self.input_usd_per_million or self.output_usd_per_million):
            raise ValueError("A priced model route is required")
        return self

    def credential(self) -> str:
        secret = os.environ.get(_CREDENTIAL_VARIABLES[self.provider], "").strip()
        return secret if len(secret) <= 512 and all("!" <= char <= "~" for char in secret) else ""

    def credential_available_for_admission(self) -> bool:
        # The API container receives only the Compose presence flags; execution
        # validates the actual credential independently in the worker.
        variable = _CREDENTIAL_VARIABLES[self.provider]
        return bool(self.credential()) or os.environ.get(f"{variable}_PRESENT") == "true"


class RouterConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: _Label
    daily_usd: _Money = Decimal("0")
    monthly_usd: _Money = Decimal("0")
    default_route: _Label | None = None
    role_routes: dict[_Label, _Label] = Field(default_factory=dict, max_length=24)
    task_routes: dict[_Label, _Label] = Field(default_factory=dict, max_length=24)
    role_task_routes: dict[_Label, _Label] = Field(default_factory=dict, max_length=24)
    override_routes: tuple[_Label, ...] = Field(default=(), max_length=24)
    routes: dict[_Label, Route] = Field(default_factory=dict, max_length=24)

    @model_validator(mode="after")
    def check_references(self) -> RouterConfig:
        references = {
            self.default_route,
            *self.role_routes.values(),
            *self.task_routes.values(),
            *self.role_task_routes.values(),
            *self.override_routes,
        }
        if any(name is not None and name not in self.routes for name in references):
            raise ValueError("Selected route does not exist")
        for name, route in self.routes.items():
            if route.fallback is None:
                continue
            if (
                route.fallback == name
                or route.fallback not in self.routes
                or self.routes[route.fallback].fallback is not None
            ):
                raise ValueError("Fallback must name one distinct terminal route")
        return self

    @property
    def fingerprint(self) -> str:
        # Content, not the operator-managed label alone, guards replay after a
        # configuration change. Config holds neither actual nor serialized secrets.
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()


def load_config(path: Path | None = None) -> RouterConfig:
    candidate = path or Path(os.environ.get("LLM_ROUTING_CONFIG") or _DEFAULT_PATH)
    try:
        # Bound loading before parsing; require plain YAML data, never Python tags.
        with candidate.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise RouterConfigurationError("Invalid LLM routing configuration")
        return RouterConfig.model_validate(yaml.safe_load(raw))
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError):
        raise RouterConfigurationError("Invalid LLM routing configuration") from None
