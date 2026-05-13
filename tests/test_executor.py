"""执行器测试：成功路径、可重试失败、不可重试失败、超时与降级。"""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel

from agent_toolkit.config import Settings
from agent_toolkit.core.executor import ToolExecutor
from agent_toolkit.core.trace import Trace
from agent_toolkit.errors import ToolExecutionError, ToolValidationError
from agent_toolkit.models import ToolCall
from agent_toolkit.tools.base import BaseTool
from agent_toolkit.tools.registry import ToolRegistry


class _FlakyTool(BaseTool):
    name = "flaky"
    description = "前 N 次失败后成功"

    def __init__(self, fail_times: int = 2, retriable: bool = True) -> None:
        self.fail_times = fail_times
        self.retriable = retriable
        self.calls = 0

    def _run(self, args: BaseModel) -> Any:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise ToolExecutionError(self.name, "临时故障", retriable=self.retriable)
        return {"ok": True}


class _SlowTool(BaseTool):
    name = "slow"
    description = "故意慢调用"

    def _run(self, args: BaseModel) -> Any:
        time.sleep(0.4)
        return {"ok": True}


def _make_executor(tool: BaseTool, **config: Any) -> tuple[ToolExecutor, Trace]:
    registry = ToolRegistry()
    registry.register(tool)
    trace = Trace(goal="test")
    settings = Settings(
        max_retries=2,
        retry_backoff_seconds=0.0,
        tool_timeout_seconds=0.05 if tool.name == "slow" else 1.0,
        **config,
    )
    return ToolExecutor(registry, settings, trace), trace


def test_success_on_first_attempt() -> None:
    tool = _FlakyTool(fail_times=0)
    executor, _ = _make_executor(tool)
    result = executor.execute(ToolCall(name="flaky"))
    assert result.success is True
    assert result.attempts == 1
    assert result.degraded is False


def test_retry_then_success() -> None:
    tool = _FlakyTool(fail_times=2)
    executor, trace = _make_executor(tool)
    result = executor.execute(ToolCall(name="flaky"))
    assert result.success is True
    assert result.attempts == 3
    assert len(trace.summary()) >= 2


def test_non_retriable_error_is_not_retried() -> None:
    tool = _FlakyTool(fail_times=5, retriable=False)
    executor, trace = _make_executor(tool)
    result = executor.execute(ToolCall(name="flaky"))
    assert result.success is False
    assert result.degraded is True
    assert result.attempts == 1
    assert trace.summary().get("tool_error") == 1
    assert trace.summary().get("tool_degraded") == 1


def test_timeout_degrades_without_crash() -> None:
    executor, trace = _make_executor(_SlowTool())
    started = time.monotonic()
    result = executor.execute(ToolCall(name="slow"))
    assert (time.monotonic() - started) < 0.3
    assert result.success is False
    assert "超时" in (result.error or "")
    assert trace.summary().get("tool_timeout") == 1


def test_validation_error_not_retried() -> None:
    from agent_toolkit.tools.builtin import WeatherTool

    executor, trace = _make_executor(WeatherTool())
    result = executor.execute(ToolCall(name="weather", arguments={"city": ""}))
    assert isinstance(ToolValidationError("weather", "x"), ToolValidationError)
    assert result.success is False
    assert result.attempts == 1
    assert trace.summary().get("tool_validation_error") == 1
