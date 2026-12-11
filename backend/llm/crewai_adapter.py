"""Explicit, tool-free CrewAI binding to the accounted application router."""

from __future__ import annotations

from asyncio import to_thread
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Self

from crewai import BaseLLM
from pydantic import BaseModel, PrivateAttr

from llm.router import (
    AccountedRouter,
    CallIdentity,
    CompletedCall,
    EffectiveRoute,
    ModelExecutionError,
)

if TYPE_CHECKING:
    from crewai import Task
    from crewai.agents.agent_builder.base_agent import BaseAgent
    from crewai.tools import BaseTool


def _never_cancelled() -> bool:
    return False


class AccountedLLM(BaseLLM):
    # Bound service objects and callbacks must not be serializable by CrewAI.
    _router: AccountedRouter = PrivateAttr()
    _identity: CallIdentity = PrivateAttr()
    _effective: EffectiveRoute = PrivateAttr()
    _cancelled: Callable[[], bool] = PrivateAttr()
    _completed_call: CompletedCall | None = PrivateAttr(default=None)

    @property
    def completed_call(self) -> CompletedCall | None:
        return self._completed_call

    @classmethod
    def bind(
        cls,
        *,
        router: AccountedRouter,
        identity: CallIdentity,
        effective: EffectiveRoute,
        cancelled: Callable[[], bool] = _never_cancelled,
    ) -> Self:
        llm = cls(model="accounted-model", provider="traiding", stream=False)
        llm._router = router
        llm._identity = identity
        llm._effective = effective
        llm._cancelled = cancelled
        return llm

    def supports_function_calling(self) -> bool:
        return False

    def supports_stop_words(self) -> bool:
        return False

    def call(
        self,
        messages: str | Sequence[Mapping[str, object]],
        tools: list[dict[str, BaseTool]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Task | None = None,
        from_agent: BaseAgent | None = None,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        # Structured evidence is validated by our application, never by
        # CrewAI's extra converter-model or a model-selected tool path.
        if tools or available_functions or response_model is not None:
            raise ModelExecutionError("LLM_UNSUPPORTED_FRAMEWORK_CALL")
        self._completed_call = self._router.complete_result(
            identity=self._identity,
            effective=self._effective,
            messages=messages,
            cancelled=self._cancelled,
        )
        return self._completed_call.text

    async def acall(
        self,
        messages: str | Sequence[Mapping[str, object]],
        tools: list[dict[str, BaseTool]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Task | None = None,
        from_agent: BaseAgent | None = None,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        return await to_thread(
            self.call,
            messages,
            tools,
            callbacks,
            available_functions,
            from_task,
            from_agent,
            response_model,
        )
