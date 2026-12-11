"""LiteLLM provider adapter. Only AccountedRouter may decide whether to call it."""

from __future__ import annotations

import os
from collections.abc import Callable
from functools import lru_cache
from importlib import import_module
from typing import Any, cast

from llm.configuration import Route
from llm.router import ModelResponse, TransportFailure

_ENDPOINTS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}


@lru_cache(maxsize=1)
def _load_completion() -> Callable[..., Any]:
    # The app provides its own versioned pricing. No remote price-table refresh,
    # telemetry or raw provider logging is needed to dispatch one text call.
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    # Import on an admitted AI attempt only; runtime Python-only checks do
    # not initialize the provider library or its optional integrations.
    litellm = import_module("litellm")

    # The pinned library exposes these settings as dynamic module globals.
    for name, value in {
        "num_retries": None,
        "telemetry": False,
        "turn_off_message_logging": True,
        "log_raw_request_response": False,
        "log_client_error_tracebacks": False,
        "log_auth_failure_key_identity": False,
        "redact_messages_in_exceptions": True,
        "redact_user_api_key_info": True,
    }.items():
        setattr(litellm, name, value)
    return cast(Callable[..., Any], litellm.completion)


def _tokens(value: object) -> int | None:
    return value if type(value) is int and 0 <= value <= 1_000_000_000 else None


def call_model(
    route: Route,
    messages: list[dict[str, str]],
    credential: str,
    temperature: float,
    max_output_tokens: int,
) -> ModelResponse:
    try:
        completion = _load_completion()
        response = completion(
            model=f"{route.provider}/{route.model}",
            api_base=_ENDPOINTS[route.provider],
            api_key=credential,
            messages=messages,
            temperature=temperature,
            max_tokens=max_output_tokens,
            timeout=route.timeout_seconds,
            stream=False,
            num_retries=0,
            max_retries=0,
            fallbacks=[],
            caching=False,
            **{"no-log": True},
        )
        choices = getattr(response, "choices", None)
        message = getattr(choices[0], "message", None) if choices else None
        content = getattr(message, "content", None)
        usage = getattr(response, "usage", None)
        actual_model = getattr(response, "model", None)
        if isinstance(actual_model, str):
            actual_model = actual_model.removeprefix(f"{route.provider}/")
        # No tool, reasoning, arbitrary vendor metadata or raw errors leave
        # this adapter. An invalid result may still have incurred usage.
        return ModelResponse(
            text=content if isinstance(content, str) else "",
            prompt_tokens=_tokens(getattr(usage, "prompt_tokens", None)),
            completion_tokens=_tokens(getattr(usage, "completion_tokens", None)),
            model=actual_model if isinstance(actual_model, str) else None,
        )
    except Exception as error:
        status = getattr(error, "status_code", None)
        retryable = (
            isinstance(error, TimeoutError)
            or error.__class__.__name__ in {"Timeout", "APIConnectionError"}
            or status in (408, 429, 500, 502, 503, 504)
        )
        raise TransportFailure(retryable=retryable) from None
