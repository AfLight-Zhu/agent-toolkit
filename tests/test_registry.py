"""工具注册表测试：重复注册、未找到工具、schema 导出与参数校验。"""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from agent_toolkit.errors import ToolNotFoundError, ToolValidationError
from agent_toolkit.models import ToolCall
from agent_toolkit.tools.base import BaseTool
from agent_toolkit.tools.builtin import CalculatorTool
from agent_toolkit.tools.registry import ToolRegistry


class _NamelessTool(BaseTool):
    name = ""

    def _run(self, args: BaseModel) -> object:
        return None


def test_register_and_get(registry: ToolRegistry) -> None:
    assert set(registry.names()) == {"calculator", "weather", "knowledge_search", "sql_query"}
    assert isinstance(registry.get("calculator"), CalculatorTool)


def test_duplicate_and_empty_name_rejected(registry: ToolRegistry) -> None:
    with pytest.raises(ToolValidationError):
        registry.register(CalculatorTool())
    with pytest.raises(ToolValidationError):
        ToolRegistry().register(_NamelessTool())


def test_get_missing_tool_raises() -> None:
    with pytest.raises(ToolNotFoundError):
        ToolRegistry().get("ghost")


def test_schemas_are_openai_compatible(registry: ToolRegistry) -> None:
    schemas = registry.schemas()
    assert len(schemas) == 4
    assert all(schema["type"] == "function" for schema in schemas)


def test_validate_call_without_execution(registry: ToolRegistry) -> None:
    validated = registry.validate_call(ToolCall(name="weather", arguments={"city": "上海"}))
    assert validated.city == "上海"
    with pytest.raises(ToolValidationError):
        registry.validate_call(ToolCall(name="weather", arguments={"city": ""}))
