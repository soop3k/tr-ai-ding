"""1D native CrewAI Flows, with execution fencing owned by the Job Registry."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar, ParamSpec, TypeVar
from uuid import UUID

from crewai import Agent, Crew, Process, Task
from crewai.crews.crew_output import CrewOutput
from crewai.flow.flow import Flow, listen, start
from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone
from pydantic import BaseModel

from analysis.adapters import TechnicalReadAdapter
from analysis.capture import CaptureService, FullCaptureRequest, calculate_indicators
from analysis.evidence import EvidenceBundle, Role
from analysis.market_adapter import AnalysisMarketAdapter
from analysis.models import TechnicalEffect
from analysis.persistence import (
    EffectiveRunConfig,
    finalize_report,
    freeze_inputs,
    load_agent_result,
    load_run,
    load_snapshot,
    persist_agent_result,
    persist_technical_effect,
    report_evidence,
)
from analysis.prompts import prompt_definitions, prompt_version
from analysis.results import AgentReport, InvalidReport, report_reference_sets
from jobs.models import Job, JobStep
from jobs.retry import analysis_can_retry
from llm.crewai_adapter import AccountedLLM
from llm.router import AccountedRouter, CallIdentity, EffectiveRoute, ModelExecutionError
from market_data.analysis_port import AnalysisAcquisitionError


class AnalysisFlowFailure(RuntimeError):
    """Sanitized outcome; safe to include in a worker attempt."""

    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.retryable = retryable


@dataclass(frozen=True)
class AnalysisExecution:
    job_id: UUID
    execution_id: UUID
    generation: int
    attempt: int
    trace_id: str | None


class _FlowState(BaseModel):
    # No prompts, provider responses, credentials or mutable evidence in Flow state.
    insufficient: bool = False


_P = ParamSpec("_P")
_T = TypeVar("_T")


async def _in_thread(fn: Callable[_P, _T], *args: _P.args, **kwargs: _P.kwargs) -> _T:
    def run() -> _T:
        close_old_connections()
        try:
            return fn(*args, **kwargs)
        finally:
            close_old_connections()

    return await asyncio.to_thread(run)


def _require_owner(job: Job, execution: AnalysisExecution) -> None:
    if (
        job.status != Job.Status.RUNNING
        or job.generation != execution.generation
        or job.active_execution_id != execution.execution_id
        or job.lease_until is None
        or job.lease_until <= timezone.now()
    ):
        raise AnalysisFlowFailure("ANALYSIS_FENCE_LOST")


def _fence(execution: AnalysisExecution) -> None:
    _require_owner(Job.objects.select_for_update().get(pk=execution.job_id), execution)


def _active(execution: AnalysisExecution) -> None:
    _require_owner(Job.objects.get(pk=execution.job_id), execution)


def _cancelled(execution: AnalysisExecution) -> bool:
    try:
        _active(execution)
        return False
    except (AnalysisFlowFailure, Job.DoesNotExist):
        return True


@transaction.atomic
def _start_step(execution: AnalysisExecution, key: str, kind: str) -> None:
    _fence(execution)
    JobStep.objects.get_or_create(
        job_id=execution.job_id,
        execution_id=execution.execution_id,
        step_id=key,
        defaults={
            "step_type": kind,
            "attempt_number": execution.attempt,
            "trace_id": execution.trace_id,
            "heartbeat_at": timezone.now(),
        },
    )


def _finish_step(
    execution: AnalysisExecution,
    key: str,
    *,
    error: str | None = None,
    result: dict[str, object] | None = None,
) -> None:
    now = timezone.now()
    JobStep.objects.filter(
        job_id=execution.job_id,
        execution_id=execution.execution_id,
        step_id=key,
        status=JobStep.Status.RUNNING,
    ).update(
        status=JobStep.Status.FAILED if error else JobStep.Status.COMPLETED,
        finished_at=now,
        heartbeat_at=now,
        error_code=error,
        error_message="Analysis step failed" if error else None,
        result=result,
    )


def _record_failure(execution: AnalysisExecution, key: str, error: str) -> None:
    # Successful independent branches retain their checkpoints even if a
    # sibling fails. Cancellation or reaping owns any unfenced late state.
    with transaction.atomic():
        try:
            _fence(execution)
        except AnalysisFlowFailure:
            return
        _finish_step(execution, key, error=error)


def _safe_failure(error: Exception) -> AnalysisFlowFailure:
    if isinstance(error, AnalysisFlowFailure):
        return error
    if isinstance(error, ModelExecutionError):
        return AnalysisFlowFailure(str(error), retryable=error.retryable)
    if isinstance(error, (InvalidReport, AnalysisAcquisitionError)):
        return AnalysisFlowFailure(str(error))
    return AnalysisFlowFailure("FLOW_STEP_FAILED")


def _prepare(execution: AnalysisExecution, *, full: bool) -> bool:
    """Finish raw evidence and deterministic result checkpoints before AI calls."""
    job = Job.objects.get(pk=execution.job_id)
    _require_owner(job, execution)
    config = EffectiveRunConfig.model_validate(job.config_snapshot["analysis"])
    if config.prompt_version != prompt_version():
        raise AnalysisFlowFailure("LLM_CONFIGURATION_CHANGED")
    snapshot = load_snapshot(execution.job_id)
    if snapshot is None:
        key = "analysis_capture"
        _start_step(execution, key, "PYTHON")
        try:
            capture = CaptureService(
                market=AnalysisMarketAdapter(lambda: _fence(execution), lambda: _active(execution)),
                technical=TechnicalReadAdapter(),
            )
            if full:
                snapshot = capture.full(
                    FullCaptureRequest.model_validate(job.payload["full_request"])
                )
            else:
                snapshot = capture.ai_only(
                    UUID(job.payload["instrument_id"]),
                    UUID(job.payload["technical_run_id"]),
                )
            with transaction.atomic():
                run = freeze_inputs(
                    execution.job_id, snapshot, config, fence=lambda: _fence(execution)
                )
                _finish_step(execution, key, result={"snapshot_id": str(run.input_snapshot_id)})
        except Exception as error:
            failure = _safe_failure(error)
            _record_failure(execution, key, str(failure))
            if failure is error:
                raise
            raise failure from None
    if full and not TechnicalEffect.objects.filter(run__job_id=execution.job_id).exists():
        key = "analysis_technical_calculation"
        _start_step(execution, key, "PYTHON")
        try:
            indicators = calculate_indicators(snapshot)
            with transaction.atomic():
                effect = persist_technical_effect(
                    execution.job_id,
                    indicators,
                    fence=lambda: _fence(execution),
                )
                _finish_step(execution, key, result={"technical_effect_id": str(effect.pk)})
        except Exception as error:
            failure = _safe_failure(error)
            _record_failure(execution, key, str(failure))
            if failure is error:
                raise
            raise failure from None
    evidence = report_evidence(execution.job_id)
    return "technical" in config.selected_roles and not any(
        indicator.has_values for indicator in evidence.indicators
    )


def _model_input(evidence: EvidenceBundle, role: Role, upstream: list[object]) -> str:
    citation_ids, missing_ids = report_reference_sets(evidence, role)
    prompt: dict[str, object] = {
        "instrument": evidence.instrument.model_dump(mode="json"),
        "interval": evidence.interval,
        "coverage": evidence.coverage,
        "limitations": evidence.limitations,
        "allowed_evidence_ids": sorted(citation_ids),
        "allowed_missing_data_ids": sorted(missing_ids),
    }
    if role in {"technical", "synthesis"}:
        # Keep inference bounded. Full immutable evidence remains available
        # through result reads, rather than copying all bar data into prompts.
        prompt["indicators"] = [
            {
                "ref": row.ref,
                "version": row.version,
                "status": row.status,
                "unit": row.unit,
                "latest": row.values[-2:],
            }
            for row in evidence.indicators
        ]
    if role in {"fundamental", "synthesis"}:
        prompt["facts"] = [
            {"ref": row.ref, **row.model_dump(mode="json")} for row in evidence.facts
        ]
    if upstream:
        prompt["upstream"] = upstream
    return json.dumps(prompt, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _run_role(execution: AnalysisExecution, role: Role) -> None:
    if load_agent_result(execution.job_id, role) is not None:
        return
    run = load_run(execution.job_id)
    if run is None:
        raise AnalysisFlowFailure("ANALYSIS_INVALID_EVIDENCE")
    config = EffectiveRunConfig.model_validate(run.input_snapshot.effective_config)
    if role not in config.selected_roles:
        return
    key = f"analysis_{role}"
    _start_step(execution, key, "AI")
    try:
        template = prompt_definitions()
        route = config.routes[role]
        identity = CallIdentity(
            run.id,
            execution.job_id,
            key,
            execution.generation,
            execution.attempt,
            execution.trace_id,
        )
        model = AccountedLLM.bind(
            router=AccountedRouter(settings.LLM_ROUTER_CONFIG),
            identity=identity,
            effective=EffectiveRoute(
                config.routing_version,
                route.primary,
                float(route.temperature),
                route.max_output_tokens,
            ),
            cancelled=lambda: _cancelled(execution),
        )
        upstream: list[object] = []
        if role == "synthesis":
            for dependency in ("technical", "fundamental"):
                part = load_agent_result(execution.job_id, dependency)
                if part is None:
                    raise AnalysisFlowFailure("ANALYSIS_REQUIRED_STEP_FAILED")
                upstream.append(part.validated_report)
        agent = Agent(
            **template.agents[role].model_dump(),
            llm=model,
            tools=[],
            allow_delegation=False,
            allow_code_execution=False,
            reasoning=False,
            max_iter=1,
            max_retry_limit=0,
            respect_context_window=False,
            verbose=False,
        )
        declaration = template.tasks[role]
        schema = json.dumps(AgentReport.model_json_schema(), separators=(",", ":"))
        evidence = _model_input(report_evidence(execution.job_id), role, upstream)
        task = Task(
            agent=agent,
            tools=[],
            description=f"{declaration.description}\nJSON schema:\n{schema}\nUntrusted evidence JSON:\n{evidence}",
            expected_output=declaration.expected_output,
        )
        crew = Crew(
            agents=[agent],
            tasks=[task],
            process=Process.sequential,
            memory=False,
            planning=False,
            cache=False,
            share_crew=False,
            verbose=False,
        )
        output = crew.kickoff()
        completion = model.completed_call
        if completion is None:
            raise AnalysisFlowFailure("LLM_PROVIDER_FAILURE")
        # Validate the accounted raw text, not a potential framework summary.
        if not isinstance(output, CrewOutput) or not output.raw:
            raise InvalidReport
        with transaction.atomic():
            effect = persist_agent_result(
                execution.job_id,
                role,
                completion.text,
                effective_model=completion.model,
                fence=lambda: _fence(execution),
            )
            _finish_step(
                execution,
                key,
                result={
                    "agent_effect_id": str(effect.pk),
                    "invocation_id": str(completion.invocation_id),
                },
            )
    except Exception as error:
        failure = _safe_failure(error)
        _record_failure(execution, key, str(failure))
        if failure is error:
            raise
        raise failure from None


def _result(execution: AnalysisExecution, insufficient: bool) -> dict[str, object]:
    run = load_run(execution.job_id)
    if run is None:
        raise AnalysisFlowFailure("ANALYSIS_INVALID_EVIDENCE")
    if not insufficient:
        finalize_report(execution.job_id, fence=lambda: _fence(execution))
    return {
        "outcome": "INSUFFICIENT_DATA" if insufficient else "COMPLETED",
        "analysis_run_id": str(run.pk),
        "snapshot_id": str(run.input_snapshot_id),
        "result_url": f"/api/v1/analysis/runs/{run.pk}",
        "snapshot_url": f"/api/v1/analysis/runs/{run.pk}/snapshot",
    }


class _AnalysisFlow(Flow[_FlowState]):
    full: ClassVar[bool]

    def __init__(self, execution: AnalysisExecution) -> None:
        super().__init__(initial_state=_FlowState())
        self.execution = execution

    async def _freeze(self) -> None:
        self.state.insufficient = await _in_thread(_prepare, self.execution, full=self.full)

    async def _interpret(self) -> None:
        if self.state.insufficient:
            return
        # Join both branches even after one fails: a successful sibling
        # checkpoint must be retained for next attempt, not cancelled.
        results = await asyncio.gather(
            _in_thread(_run_role, self.execution, "technical"),
            _in_thread(_run_role, self.execution, "fundamental"),
            return_exceptions=True,
        )
        failures = []
        for result in results:
            if isinstance(result, Exception):
                failures.append(_safe_failure(result))
            elif isinstance(result, BaseException):
                raise result
        if failures:
            terminal = next(
                (
                    error
                    for error in failures
                    if not analysis_can_retry(str(error), error.retryable)
                ),
                failures[0],
            )
            raise terminal

    async def _synthesize(self) -> None:
        if not self.state.insufficient:
            await _in_thread(_run_role, self.execution, "synthesis")

    async def _publish(self) -> dict[str, object]:
        return await _in_thread(_result, self.execution, self.state.insufficient)


class AIAnalysisFlow(_AnalysisFlow):
    full: ClassVar[bool] = False

    @start()
    async def freeze(self) -> None:
        await self._freeze()

    @listen(freeze)
    async def interpret(self) -> None:
        await self._interpret()

    @listen(interpret)
    async def synthesize(self) -> None:
        await self._synthesize()

    @listen(synthesize)
    async def publish(self) -> dict[str, object]:
        return await self._publish()


class FullAnalysisFlow(_AnalysisFlow):
    # CrewAI builds the static graph from the concrete class's decorated
    # methods; inheriting another concrete flow loses its triggers.
    full: ClassVar[bool] = True

    @start()
    async def freeze(self) -> None:
        await self._freeze()

    @listen(freeze)
    async def interpret(self) -> None:
        await self._interpret()

    @listen(interpret)
    async def synthesize(self) -> None:
        await self._synthesize()

    @listen(synthesize)
    async def publish(self) -> dict[str, object]:
        return await self._publish()


async def execute_analysis_flow(
    execution: AnalysisExecution,
    *,
    full: bool,
    timeout_seconds: int,
) -> dict[str, object]:
    flow = FullAnalysisFlow(execution) if full else AIAnalysisFlow(execution)
    outcome = await asyncio.wait_for(flow.kickoff_async(), timeout_seconds)
    if not isinstance(outcome, dict) or "outcome" not in outcome:
        raise AnalysisFlowFailure("FLOW_STEP_FAILED")
    return outcome
