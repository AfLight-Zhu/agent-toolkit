"""规则 LLM 测试：工具选择顺序、参数抽取与最终答案汇总。"""

from __future__ import annotations

from agent_toolkit.llm.mock import RuleBasedLLM
from agent_toolkit.tools.builtin import register_default_tools
from agent_toolkit.tools.registry import ToolRegistry


def test_selects_calculator_and_extracts_args() -> None:
    schemas = register_default_tools(ToolRegistry()).schemas()
    response = RuleBasedLLM().generate(goal="计算 6 乘以 7", history=[], tool_schemas=schemas)
    assert response.tool_calls[0].name == "calculator"
    assert response.tool_calls[0].arguments == {"a": 6.0, "b": 7.0, "op": "mul"}


def test_tool_order_follows_goal() -> None:
    schemas = register_default_tools(ToolRegistry()).schemas()
    llm = RuleBasedLLM()
    first = llm.generate(goal="北京天气怎么样", history=[], tool_schemas=schemas)
    assert first.tool_calls[0].name == "weather"
    assert first.tool_calls[0].arguments["city"] == "北京"


def test_final_answer_after_observation() -> None:
    schemas = register_default_tools(ToolRegistry()).schemas()
    history = [
        {
            "role": "tool",
            "tool_name": "calculator",
            "content": "{'result': 42}",
            "success": True,
        }
    ]
    response = RuleBasedLLM().generate(goal="计算 6 乘以 7", history=history, tool_schemas=schemas)
    assert response.final_answer is not None
    assert "42" in response.final_answer
    assert response.tool_calls == []
