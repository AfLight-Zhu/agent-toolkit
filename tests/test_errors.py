"""类型化异常体系测试。"""

from __future__ import annotations

from agent_toolkit.errors import (
    AgentToolkitError,
    BudgetExceededError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolValidationError,
)


def test_error_codes_and_messages() -> None:
    assert ToolNotFoundError("x").code == "TOOL_NOT_FOUND"
    assert "x" in str(ToolNotFoundError("x"))
    assert ToolValidationError("calc", "bad").code == "TOOL_VALIDATION"
    assert BudgetExceededError("over").code == "BUDGET_EXCEEDED"


def test_retriable_flag_defaults_true() -> None:
    assert ToolExecutionError("t", "e").retriable is True
    assert ToolExecutionError("t", "e", retriable=False).retriable is False
    assert isinstance(ToolExecutionError("t", "e"), AgentToolkitError)
