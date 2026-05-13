"""核心模型测试：Function Calling schema 导出与结果观察文本。"""

from __future__ import annotations

from agent_toolkit.models import ToolCall, ToolParameter, ToolResult, ToolSchema


def test_openai_schema_export() -> None:
    schema = ToolSchema(
        name="calc",
        description="计算",
        parameters=[
            ToolParameter(name="a", type="number", description="左操作数"),
            ToolParameter(name="op", type="string", description="操作", enum=["add", "sub"]),
        ],
    )
    exported = schema.to_openai_schema()
    function = exported["function"]
    assert exported["type"] == "function"
    assert function["name"] == "calc"
    assert function["parameters"]["properties"]["op"]["enum"] == ["add", "sub"]
    assert function["parameters"]["required"] == ["a", "op"]


def test_tool_call_ids_are_unique() -> None:
    assert ToolCall(name="t").call_id != ToolCall(name="t").call_id


def test_tool_result_observation() -> None:
    ok = ToolResult(call_id="c", name="t", success=True, output=42)
    bad = ToolResult(call_id="c", name="t", success=False, error="boom")
    assert ok.observation == "42"
    assert bad.observation.startswith("ERROR")
