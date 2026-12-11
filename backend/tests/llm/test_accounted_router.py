from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest

from llm import router
from llm.configuration import RouterConfig, RouterConfigurationError, load_config

pytestmark = pytest.mark.unit
MESSAGES = [{"role": "user", "content": "Interpret frozen evidence."}]
CALL = router.CallIdentity(
    run_id=UUID(int=1), job_id=UUID(int=2), step_key="technical", generation=1, attempt=1
)


@pytest.fixture()
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "routing.yaml"
    path.write_text(
        """
version: test-routes-v1
daily_usd: 2
monthly_usd: 10
default_route: primary
role_routes:
  technical: fallback
task_routes:
  analyze: primary
role_task_routes:
  technical:analyze: fallback
override_routes: [primary, fallback]
routes:
  primary:
    provider: openai
    model: model-primary
    pricing_version: price-v1
    input_usd_per_million: 1
    output_usd_per_million: 2
    fallback: fallback
  fallback:
    provider: anthropic
    model: model-fallback
    pricing_version: price-v1
    input_usd_per_million: 2
    output_usd_per_million: 4
""",
        encoding="utf-8",
    )
    return path


@pytest.fixture()
def config(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> RouterConfig:
    monkeypatch.setenv("OPENAI_API_KEY", "primary-secret-not-to-be-persisted")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secondary-secret-not-to-be-persisted")
    return load_config(config_path)


@pytest.fixture()
def accounting() -> tuple[Mock, Mock]:
    return Mock(return_value=True), Mock()


def test_defaults_and_missing_credentials_fail_closed(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, accounting: tuple[Mock, Mock]
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    reserve, settle = accounting
    transport = Mock()
    configured = router.AccountedRouter(load_config(config_path), transport, reserve, settle)
    default = router.AccountedRouter(load_config(), transport, reserve, settle)
    for service in (default, configured):
        with pytest.raises(router.ModelExecutionError, match="LLM_NOT_CONFIGURED"):
            service.resolve(role="technical", task="analyze")
    reserve.assert_not_called()
    settle.assert_not_called()
    transport.assert_not_called()


def test_safe_routing_precedence_and_version(config: RouterConfig) -> None:
    service = router.AccountedRouter(config)
    assert service.resolve(role="technical", task="analyze").route == "fallback"
    assert service.resolve(role="technical", task="other").route == "fallback"
    assert service.resolve(role="fundamental", task="analyze").route == "primary"
    assert service.resolve(role="synthesis", task="synthesize").route == "primary"
    chosen = service.resolve(role="technical", task="analyze", override="primary")
    assert chosen.route == "primary"
    assert "secret" not in repr(chosen)
    assert "secret" not in repr(config)
    with pytest.raises(router.ModelExecutionError, match="LLM_INVALID_ROUTE"):
        service.resolve(role="technical", task="analyze", override="not-allowed")
    with pytest.raises(router.ModelExecutionError, match="LLM_INVALID_PARAMETERS"):
        service.resolve(role="technical", task="analyze", max_output_tokens=1_000_000)


def test_one_accounting_record_for_each_actual_dispatch_and_no_replay(
    config: RouterConfig, accounting: tuple[Mock, Mock]
) -> None:
    reserve, settle = accounting

    def transport(*args: object) -> router.ModelResponse:
        assert reserve.call_count == 1
        return router.ModelResponse(
            text="Finding", prompt_tokens=21, completion_tokens=5, model="model-primary"
        )

    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")
    assert service.complete(identity=CALL, effective=effective, messages=MESSAGES) == "Finding"
    reservation = reserve.call_args.args[0]
    assert reservation.config_version == effective.config_version
    assert reserve.call_args.kwargs["limits"].daily_usd == Decimal("2")
    assert reserve.call_args.kwargs["max_prompt_tokens"] > 0
    assert settle.call_args.args[0] == reservation.invocation_id
    assert settle.call_args.kwargs["outcome"] == "CHARGED"
    assert settle.call_args.kwargs["prompt_tokens"] == 21
    assert settle.call_args.kwargs["completion_tokens"] == 5
    assert "payload" not in settle.call_args.kwargs
    reserve.return_value = False
    with pytest.raises(router.ModelExecutionError, match="LLM_INVOCATION_REPLAY"):
        service.complete(identity=CALL, effective=effective, messages=MESSAGES)
    settle.assert_called_once()


def test_bounded_fallback_keeps_unknown_charge_and_sanitizes_errors(
    config: RouterConfig, accounting: tuple[Mock, Mock]
) -> None:
    reserve, settle = accounting
    transport = Mock(
        side_effect=[
            router.TransportFailure(retryable=True),
            router.ModelResponse(
                text="Finding", prompt_tokens=None, completion_tokens=4, model="model-fallback"
            ),
        ]
    )
    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")
    assert service.complete(identity=CALL, effective=effective, messages=MESSAGES) == "Finding"
    assert transport.call_count == reserve.call_count == settle.call_count == 2
    invocations = [call.args[0] for call in reserve.call_args_list]
    assert len({invocation.invocation_id for invocation in invocations}) == 2
    assert [invocation.provider for invocation in invocations] == ["openai", "anthropic"]
    assert [call.kwargs["outcome"] for call in settle.call_args_list] == ["UNKNOWN", "UNKNOWN"]
    assert settle.call_args.kwargs["completion_tokens"] == 4


def test_cancellation_between_admission_and_dispatch_releases_known_noncharge(
    config: RouterConfig, accounting: tuple[Mock, Mock]
) -> None:
    reserve, settle = accounting
    transport = Mock()
    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")

    def cancelled() -> bool:
        return reserve.called

    with pytest.raises(router.ModelExecutionError, match="LLM_CANCELLED"):
        service.complete(identity=CALL, effective=effective, messages=MESSAGES, cancelled=cancelled)
    transport.assert_not_called()
    assert settle.call_args.kwargs["outcome"] == "NON_CHARGE"


def test_invalid_config_never_echoes_credentials(
    tmp_path: Path,
) -> None:
    path = tmp_path / "routing.yaml"
    path.write_text("version: config-v1\napi_key: DO-NOT-ECHO", encoding="utf-8")
    with pytest.raises(RouterConfigurationError) as error:
        load_config(path)
    assert "DO-NOT-ECHO" not in str(error.value)


def test_no_fallback_after_budget_denial(
    config: RouterConfig, accounting: tuple[Mock, Mock]
) -> None:
    from llm.budget import BudgetDenied

    reserve, settle = accounting
    reserve.side_effect = BudgetDenied("safe denied")
    transport = Mock()
    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")
    with pytest.raises(router.ModelExecutionError, match="LLM_BUDGET_EXCEEDED"):
        service.complete(identity=CALL, effective=effective, messages=MESSAGES)
    reserve.assert_called_once()
    transport.assert_not_called()
    settle.assert_not_called()


@pytest.mark.parametrize(
    "text",
    [
        "<think>private</think>",
        "primary-secret-not-to-be-persisted",
        r'{"summary":"primary-\u0073ecret-not-to-be-persisted"}',
        r'{"summary":"\u003cthink>private\u003c/think>"}',
    ],
)
def test_response_reasoning_and_credentials_are_not_returned(
    config: RouterConfig, accounting: tuple[Mock, Mock], text: str
) -> None:
    reserve, settle = accounting
    actual = "model-primary"
    transport = Mock(
        return_value=router.ModelResponse(
            text=text,
            prompt_tokens=21,
            completion_tokens=5,
            model=actual,
        )
    )
    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")
    with pytest.raises(router.ModelExecutionError) as error:
        service.complete(identity=CALL, effective=effective, messages=MESSAGES)
    assert str(error.value) == "LLM_UNSAFE_RESPONSE"
    assert settle.call_args.kwargs["actual_model"] == actual
    assert "private" not in repr(settle.call_args)
    assert "secret" not in repr(settle.call_args)


def test_native_crewai_text_task_dispatches_once(
    config: RouterConfig, accounting: tuple[Mock, Mock]
) -> None:
    from crewai import Agent, Crew, Task

    from llm.crewai_adapter import AccountedLLM

    reserve, settle = accounting
    transport = Mock(
        return_value=router.ModelResponse(
            text='Final Answer: {"summary": "Observed trend"}',
            prompt_tokens=400,
            completion_tokens=12,
            model="model-primary",
        )
    )
    service = router.AccountedRouter(config, transport, reserve, settle)
    effective = service.resolve(role="technical", task="analyze", override="primary")
    llm = AccountedLLM.bind(router=service, identity=CALL, effective=effective)
    agent = Agent(
        role="Technical",
        goal="Report frozen evidence.",
        backstory="Report reader.",
        llm=llm,
        tools=[],
        allow_delegation=False,
        max_iter=1,
        max_retry_limit=0,
        reasoning=False,
        respect_context_window=False,
    )
    task = Task(
        description="Summarize available data from the report.",
        expected_output="One JSON object.",
        agent=agent,
    )
    result = Crew(
        agents=[agent],
        tasks=[task],
        memory=False,
        planning=False,
        share_crew=False,
        tracing=False,
    ).kickoff()
    assert "Observed trend" in result.raw
    assert llm.completed_call is not None
    assert llm.completed_call.model == "model-primary"
    assert "cache_breakpoint" not in repr(transport.call_args)
    reserve.assert_called_once()
    transport.assert_called_once()
    settle.assert_called_once()
