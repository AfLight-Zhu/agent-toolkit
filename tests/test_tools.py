"""内置工具测试：参数校验、计算正确性、检索打分与 SQL 安全边界。"""

from __future__ import annotations

import pytest

from agent_toolkit.errors import ToolExecutionError, ToolValidationError
from agent_toolkit.models import ToolCall
from agent_toolkit.tools.builtin import (
    CalculatorTool,
    KnowledgeSearchTool,
    SQLQueryTool,
    WeatherTool,
)


def test_calculator_add_and_mul() -> None:
    assert CalculatorTool().execute({"a": 2, "b": 3, "op": "add"})["result"] == 5
    assert CalculatorTool().execute({"a": 4, "b": 5, "op": "mul"})["result"] == 20


def test_calculator_div_by_zero_is_non_retriable() -> None:
    with pytest.raises(ToolExecutionError) as exc:
        CalculatorTool().execute({"a": 1, "b": 0, "op": "div"})
    assert exc.value.retriable is False


def test_calculator_invalid_enum_raises_validation_error() -> None:
    with pytest.raises(ToolValidationError):
        CalculatorTool().execute({"a": 1, "b": 2, "op": "power"})


def test_weather_known_and_unknown_city() -> None:
    assert WeatherTool().execute({"city": "北京"})["condition"] == "晴"
    assert WeatherTool().execute({"city": "火星"})["source"] == "mock"


def test_knowledge_search_scores_and_top_k() -> None:
    result = KnowledgeSearchTool().execute({"query": "ReAct 循环", "top_k": 1})
    assert len(result["results"]) == 1
    assert "ReAct" in result["results"][0]["title"]


def test_sql_query_blocks_write_by_default() -> None:
    with pytest.raises(ToolExecutionError) as exc:
        SQLQueryTool().execute({"sql": "DROP TABLE sales"})
    assert "安全策略" in str(exc.value)


def test_sql_query_select_returns_mock_rows() -> None:
    result = SQLQueryTool().execute({"sql": "SELECT * FROM sales"})
    assert result["row_count"] == 3
    assert result["columns"][0] == "id"


def test_tool_schema_from_args_model() -> None:
    schema = CalculatorTool().schema()
    names = {param.name for param in schema.parameters}
    assert {"a", "b", "op"} == names
    op_param = next(param for param in schema.parameters if param.name == "op")
    assert op_param.enum == ["add", "sub", "mul", "div"]


def test_tool_call_through_registry(registry: object) -> None:
    from agent_toolkit.tools.registry import ToolRegistry

    assert isinstance(registry, ToolRegistry)
    result = registry.execute(ToolCall(name="calculator", arguments={"a": 6, "b": 7, "op": "add"}))
    assert result["result"] == 13
