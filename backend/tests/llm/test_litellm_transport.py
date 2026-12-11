from __future__ import annotations

from decimal import Decimal
from typing import Any

import httpx
import pytest

from llm.configuration import Route
from llm.litellm_transport import call_model
from llm.router import TransportFailure

pytestmark = pytest.mark.unit
_MODEL = "gpt-4o-mini-2024-07-18"


@pytest.mark.parametrize("status", [200, 429])
def test_pinned_litellm_opens_one_http_request_without_sdk_retries(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    requests: list[httpx.Request] = []

    def send(_client: httpx.Client, request: httpx.Request, **_kwargs: Any) -> httpx.Response:
        requests.append(request)
        assert request.url == "https://api.openai.com/v1/chat/completions"
        assert request.headers.get("Authorization") == "Bearer stub-key"
        body: dict[str, Any]
        if status == 200:
            body = {
                "id": "test-call",
                "object": "chat.completion",
                "created": 1,
                "model": _MODEL,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Observed result."},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
            }
        else:
            body = {"error": {"message": "provider-private error", "type": "rate_limit_error"}}
        return httpx.Response(status, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "send", send)
    route = Route(
        provider="openai",
        model=_MODEL,
        pricing_version="test-price",
        input_usd_per_million=Decimal("1"),
        output_usd_per_million=Decimal("2"),
    )
    if status == 200:
        result = call_model(
            route, [{"role": "user", "content": "Test input"}], "stub-key", 0.0, 100
        )
        assert (result.text, result.prompt_tokens, result.completion_tokens, result.model) == (
            "Observed result.",
            2,
            3,
            _MODEL,
        )
    else:
        with pytest.raises(TransportFailure) as failure:
            call_model(route, [{"role": "user", "content": "Test input"}], "stub-key", 0.0, 100)
        assert failure.value.retryable
        assert str(failure.value) == "LLM_PROVIDER_FAILURE"
    assert len(requests) == 1
