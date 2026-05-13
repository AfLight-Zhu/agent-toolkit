"""ReAct Agent 测试：正常收敛、多工具、Trace、预算守卫与死循环检测。"""

from __future__ import annotations

from typing import Any

from agent_toolkit.config import Settings
from agent_toolkit.core.agent import ReActAgent
from agent_toolkit.core.trace import Trace
from agent_toolkit.errors import BudgetExceededError
from agent_toolkit.llm.base import LLMProvider, LLMResponse
from agent_toolkit.llm.mock import RuleBasedLLM
from agent_toolkit.memory.long_term import LongTermMemory
from agent_toolkit.models import ToolCall
from agent_toolkit.tools.builtin import register_default_tools
from agent_toolkit.tools.registry import ToolRegistry


class _RepeatingLLM(LLMProvider):
    """总是要求调用同一个工具，用于触发重复调用检测。"""

    def __init__(self) -> None:
        self.count = 0

    def generate(
        self,
        *,
        goal: str,
        history: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        self.count += 1
        return LLMResponse(
            thought="重复调用",
            tool_calls=[ToolCall(name="calculator", arguments={"a": 1, "b": 2, "op": "add"})],
        )


def test_single_tool_run_converges(agent: ReActAgent) -> None:
    result = agent.run("计算 12 乘以 5")
    assert result.success is True
    assert result.tool_calls_count == 1
    assert len(result.steps) == 2
    assert "60.0" in result.answer


def test_multi_tool_run(agent: ReActAgent) -> None:
    result = agent.run("计算 3+4 然后查询华东区销售")
    assert result.success is True
    assert result.tool_calls_count == 2
    assert "7.0" in result.answer
    assert "华东" in result.answer


def test_trace_records_key_events(settings: Settings, registry: ToolRegistry) -> None:
    trace = Trace(goal="trace")
    agent = ReActAgent(llm=RuleBasedLLM(), registry=registry, settings=settings, trace=trace)
    agent.run("上海天气怎么样")
    summary = trace.summary()
    assert summary.get("agent_start") == 1
    assert summary.get("plan_created") == 1
    assert summary.get("tool_success", 0) >= 1
    assert summary.get("agent_finish") == 1
    assert trace.to_dict()["goal"] == "上海天气怎么样"


def test_max_steps_budget_guard(settings: Settings, registry: ToolRegistry) -> None:
    tight = settings.model_copy(update={"max_steps": 1})
    agent = ReActAgent(llm=RuleBasedLLM(), registry=registry, settings=tight)
    result = agent.run("计算 1+1 然后查询销售")
    assert result.success is False
    assert "最大步数" in (result.error or "")


def test_repeated_call_detected(settings: Settings, registry: ToolRegistry) -> None:
    llm = _RepeatingLLM()
    agent = ReActAgent(llm=llm, registry=registry, settings=settings)
    result = agent.run("无意义重复")
    assert result.success is False
    assert "重复工具调用" in (result.error or "")
    assert llm.count <= 3


def test_long_term_memory_promoted(settings: Settings, registry: ToolRegistry) -> None:
    memory = LongTermMemory()
    agent = ReActAgent(llm=RuleBasedLLM(), registry=registry, settings=settings, long_memory=memory)
    agent.run("计算 8 乘以 8")
    assert len(memory) == 1
    assert len(memory.search("calculator")) == 1


def test_api_quick_run() -> None:
    from agent_toolkit import quick_run

    result = quick_run("计算 2 加 3")
    assert result.success is True
    assert "5.0" in result.answer


def test_budget_exceeded_error_type() -> None:
    assert isinstance(BudgetExceededError("x"), BudgetExceededError)


def test_unregistered_tool_degrades(settings: Settings) -> None:
    registry = register_default_tools(ToolRegistry())

    class _GhostLLM(LLMProvider):
        def generate(self, *, goal: str, history: list, tool_schemas: list) -> LLMResponse:
            return LLMResponse(thought="调用不存在工具", tool_calls=[ToolCall(name="ghost")])

    agent = ReActAgent(llm=_GhostLLM(), registry=registry, settings=settings)
    result = agent.run("触发未注册工具")
    assert result.success is False
    assert any(step.tool_result and step.tool_result.degraded for step in result.steps)
