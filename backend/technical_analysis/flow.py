"""Python-only CrewAI Flow for durable manual technical-analysis jobs."""

from __future__ import annotations

import asyncio
from typing import Any, ClassVar
from typing import cast
from uuid import UUID

from crewai.flow.flow import Flow, start
from pydantic import BaseModel

from .application import execute_technical_analysis


class _TechnicalState(BaseModel):
    job_id: str
    execution_id: str
    generation: int
    outcome: dict[str, Any] | None = None


class TechnicalAnalysisFlow(Flow[_TechnicalState]):
    step_name: ClassVar[str] = "technical_calculation"

    def __init__(self, job_id: UUID, execution_id: UUID, generation: int) -> None:
        super().__init__(
            initial_state=_TechnicalState(
                job_id=str(job_id), execution_id=str(execution_id), generation=generation
            )
        )

    @start()
    def calculate(self) -> dict[str, Any]:
        outcome = execute_technical_analysis(
            UUID(self.state.job_id),
            execution_id=UUID(self.state.execution_id),
            generation=self.state.generation,
        )
        self.state.outcome = outcome
        return outcome


def _kickoff(job_id: UUID, execution_id: UUID, generation: int) -> dict[str, Any]:
    flow = TechnicalAnalysisFlow(job_id, execution_id, generation)
    result = flow.kickoff()
    if isinstance(result, dict):
        return result
    if flow.state.outcome is None:
        raise RuntimeError("technical-analysis Flow completed without a result")
    return cast(dict[str, Any], flow.state.outcome)


async def execute_technical_flow(
    job_id: UUID, *, execution_id: UUID, generation: int, timeout_seconds: float = 110
) -> dict[str, Any]:
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_kickoff, job_id, execution_id, generation), timeout_seconds
        )
    except asyncio.TimeoutError as exc:
        raise TimeoutError("FLOW_STEP_TIMEOUT") from exc
