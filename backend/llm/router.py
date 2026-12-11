"""Single, fail-closed dispatch boundary for synchronous model attempts."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from re import fullmatch
from time import monotonic
from typing import Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

from llm import budget
from llm.configuration import Route, RouterConfig


class ModelExecutionError(RuntimeError):
    """Safe application error; provider errors and credential values are not propagated."""

    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.retryable = retryable


class TransportFailure(RuntimeError):
    def __init__(self, *, retryable: bool = False) -> None:
        super().__init__("LLM_PROVIDER_FAILURE")
        self.retryable = retryable


@dataclass(frozen=True)
class CallIdentity:
    run_id: UUID
    job_id: UUID
    step_key: str
    generation: int
    attempt: int
    trace_id: str | None = None


@dataclass(frozen=True)
class EffectiveRoute:
    """Safe frozen routing descriptor; persist as part of the effective run config."""

    config_version: str
    route: str
    temperature: float
    max_output_tokens: int | None = None


@dataclass(frozen=True)
class ModelResponse:
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None
    model: str | None = None


@dataclass(frozen=True)
class CompletedCall:
    text: str
    provider: str
    model: str
    invocation_id: UUID


class ModelTransport(Protocol):
    def __call__(
        self,
        route: Route,
        messages: list[dict[str, str]],
        credential: str,
        temperature: float,
        max_output_tokens: int,
    ) -> ModelResponse: ...


def _never_cancelled() -> bool:
    return False


def _messages(messages: str | Sequence[Mapping[str, object]]) -> list[dict[str, str]]:
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    if not 1 <= len(messages) <= 64:
        raise ModelExecutionError("LLM_INVALID_MESSAGES")
    result: list[dict[str, str]] = []
    for message in messages:
        role, content = message.get("role"), message.get("content")
        if (
            role not in ("system", "user", "assistant")
            or not isinstance(role, str)
            or not isinstance(content, str)
            or set(message) - {"role", "content", "cache_breakpoint"}
            or type(message.get("cache_breakpoint", False)) is not bool
        ):
            raise ModelExecutionError("LLM_INVALID_MESSAGES")
        # CrewAI annotates its plain-text prompt with a cache hint. Strip the
        # marker: no vendor caching side effects may share this invocation.
        result.append({"role": role, "content": content})
    return result


def _invocation_id(identity: CallIdentity, index: int) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"traiding:llm/{identity.run_id}/{identity.job_id}/{identity.step_key}/"
        f"{identity.generation}/{identity.attempt}/{index}",
    )


def _validate_prompt_cap(messages: list[dict[str, str]], limit: int) -> None:
    try:
        # Plain text only: UTF-8 bytes overestimate subword token count, with
        # additional headroom for provider-side chat message framing.
        conservative = 128 + sum(
            len(item["role"]) + len(item["content"].encode("utf-8")) + 64 for item in messages
        )
    except UnicodeError:
        raise ModelExecutionError("LLM_INVALID_MESSAGES") from None
    if conservative > limit:
        raise ModelExecutionError("LLM_INPUT_TOO_LARGE")


def _safe_result(text: str, configured_credentials: Sequence[str]) -> str:
    if not text.strip():
        raise ModelExecutionError("LLM_UNSAFE_RESPONSE")
    queue: list[object] = [text]
    try:
        # JSON escapes must not hide a credential or reasoning tag that will
        # reappear when the evidence-backed report is decoded and displayed.
        queue.append(json.loads(text))
    except (ValueError, RecursionError):
        pass
    while queue:
        value = queue.pop()
        if isinstance(value, str):
            lowered = value.lower()
            if any(
                tag in lowered for tag in ("<think", "<reasoning", "</think", "</reasoning")
            ) or any(secret and secret in value for secret in configured_credentials):
                raise ModelExecutionError("LLM_UNSAFE_RESPONSE")
        elif isinstance(value, dict):
            queue.extend(value)
            queue.extend(value.values())
        elif isinstance(value, list):
            queue.extend(value)
    return text


def _default_transport(
    route: Route,
    messages: list[dict[str, str]],
    credential: str,
    temperature: float,
    max_output_tokens: int,
) -> ModelResponse:
    from llm.litellm_transport import call_model

    return call_model(route, messages, credential, temperature, max_output_tokens)


class AccountedRouter:
    def __init__(
        self,
        config: RouterConfig,
        transport: ModelTransport = _default_transport,
        reserve: Callable[..., bool] = budget.reserve,
        settle: Callable[..., None] = budget.settle,
    ) -> None:
        self.config = config
        self._transport = transport
        self._reserve = reserve
        self._settle = settle

    def resolve(
        self,
        *,
        role: str,
        task: str,
        override: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        require_credential: bool = True,
    ) -> EffectiveRoute:
        if override is not None and override not in self.config.override_routes:
            raise ModelExecutionError("LLM_INVALID_ROUTE")
        name = (
            override
            or self.config.role_task_routes.get(f"{role}:{task}")
            or self.config.task_routes.get(task)
            or self.config.role_routes.get(role)
            or self.config.default_route
        )
        if name is None:
            raise ModelExecutionError("LLM_NOT_CONFIGURED")
        route = self.config.routes[name]
        if require_credential and not route.credential():
            raise ModelExecutionError("LLM_NOT_CONFIGURED")
        result = EffectiveRoute(
            self.config.fingerprint,
            name,
            route.temperature if temperature is None else temperature,
            max_output_tokens,
        )
        self._validate_effective(result, route)
        return result

    @staticmethod
    def _validate_effective(effective: EffectiveRoute, route: Route) -> None:
        if (
            not 0 <= effective.temperature <= 2
            or effective.max_output_tokens is not None
            and (
                type(effective.max_output_tokens) is not int
                or not 1 <= effective.max_output_tokens <= route.max_output_tokens
            )
        ):
            raise ModelExecutionError("LLM_INVALID_PARAMETERS")

    def complete(
        self,
        *,
        identity: CallIdentity,
        effective: EffectiveRoute,
        messages: str | Sequence[Mapping[str, object]],
        cancelled: Callable[[], bool] = _never_cancelled,
    ) -> str:
        return self.complete_result(
            identity=identity, effective=effective, messages=messages, cancelled=cancelled
        ).text

    def complete_result(
        self,
        *,
        identity: CallIdentity,
        effective: EffectiveRoute,
        messages: str | Sequence[Mapping[str, object]],
        cancelled: Callable[[], bool] = _never_cancelled,
    ) -> CompletedCall:
        if cancelled():
            raise ModelExecutionError("LLM_CANCELLED")
        if effective.config_version != self.config.fingerprint:
            raise ModelExecutionError("LLM_CONFIGURATION_CHANGED")
        primary = self.config.routes.get(effective.route)
        if primary is None:
            raise ModelExecutionError("LLM_INVALID_ROUTE")
        self._validate_effective(effective, primary)
        normalized = _messages(messages)
        routes = [primary]
        if primary.fallback is not None:
            routes.append(self.config.routes[primary.fallback])
        for index, route in enumerate(routes):
            try:
                return self._attempt(identity, index, route, effective, normalized, cancelled)
            except TransportFailure as error:
                if not error.retryable or index == len(routes) - 1:
                    raise ModelExecutionError(
                        "LLM_PROVIDER_FAILURE",
                        retryable=error.retryable,
                    ) from None
        raise AssertionError("At least one route must be attempted")

    def _attempt(
        self,
        identity: CallIdentity,
        index: int,
        route: Route,
        effective: EffectiveRoute,
        messages: list[dict[str, str]],
        cancelled: Callable[[], bool],
    ) -> CompletedCall:
        if cancelled():
            raise ModelExecutionError("LLM_CANCELLED")
        credential = route.credential()
        if not credential:
            raise ModelExecutionError("LLM_NOT_CONFIGURED")
        _validate_prompt_cap(messages, route.max_prompt_tokens)
        output_cap = min(
            effective.max_output_tokens or route.max_output_tokens, route.max_output_tokens
        )
        invocation_id = _invocation_id(identity, index)
        try:
            admitted = self._reserve(
                budget.InvocationIdentity(
                    invocation_id=invocation_id,
                    run_id=identity.run_id,
                    job_id=identity.job_id,
                    step_key=identity.step_key,
                    generation=identity.generation,
                    attempt=identity.attempt,
                    route_index=index,
                    provider=route.provider,
                    model=route.model,
                    trace_id=identity.trace_id,
                    config_version=effective.config_version,
                ),
                limits=budget.BudgetLimits(self.config.daily_usd, self.config.monthly_usd),
                pricing=budget.Pricing(
                    route.pricing_version, route.input_usd_per_million, route.output_usd_per_million
                ),
                max_prompt_tokens=route.max_prompt_tokens,
                max_completion_tokens=output_cap,
            )
        except budget.BudgetDenied:
            raise ModelExecutionError("LLM_BUDGET_EXCEEDED") from None
        except budget.BudgetError:
            raise ModelExecutionError("LLM_ACCOUNTING_UNAVAILABLE") from None
        if not admitted:
            raise ModelExecutionError("LLM_INVOCATION_REPLAY")
        if cancelled():
            self._settle(invocation_id, outcome="NON_CHARGE", duration_ms=0)
            raise ModelExecutionError("LLM_CANCELLED")
        started = monotonic()
        try:
            result = self._transport(route, messages, credential, effective.temperature, output_cap)
        except Exception as error:
            self._settle(
                invocation_id, outcome="UNKNOWN", duration_ms=int((monotonic() - started) * 1000)
            )
            if isinstance(error, TransportFailure):
                raise error from None
            raise TransportFailure() from None
        config_credentials = [item.credential() for item in self.config.routes.values()]
        actual_model = result.model
        if actual_model is not None and not fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,127}", actual_model
        ):
            actual_model = None
        if actual_model is not None and any(
            key and key in actual_model for key in config_credentials
        ):
            actual_model = None
        known = (
            result.prompt_tokens is not None
            and result.completion_tokens is not None
            and actual_model == route.model
        )
        self._settle(
            invocation_id,
            outcome="CHARGED" if known else "UNKNOWN",
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            duration_ms=int((monotonic() - started) * 1000),
            actual_model=actual_model,
        )
        if cancelled():
            raise ModelExecutionError("LLM_CANCELLED")
        if actual_model != route.model:
            raise ModelExecutionError("LLM_UNEXPECTED_MODEL")
        return CompletedCall(
            text=_safe_result(result.text, config_credentials),
            provider=route.provider,
            model=actual_model,
            invocation_id=invocation_id,
        )
