"""本地规则版 LLM：零网络依赖即可演示 Function Calling 的完整 Agent 循环。

它不是真实大模型，而是基于关键词与正则的确定性决策器，用于：
1. 离线演示与测试；2. 作为真实 LLMProvider 的替换基准。
"""

from __future__ import annotations

import re
from typing import Any

from ..models import ToolCall
from .base import LLMProvider, LLMResponse

# 关键词按“目标串中出现位置”排序，决定工具调用顺序
_TOOL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "calculator": ("计算", "加", "减", "乘", "除以", "+", "×", "*", "÷"),
    "weather": ("天气", "气温"),
    "knowledge_search": ("知识库", "文档", "检索", "查资料"),
    "sql_query": ("sql", "select", "数据库", "数据表", "查询"),
}

_CITY_KEYWORDS = ("北京", "上海", "广州", "深圳", "杭州", "成都")

_OP_MAP = {
    "加": "add",
    "+": "add",
    "减": "sub",
    "乘": "mul",
    "乘以": "mul",
    "*": "mul",
    "×": "mul",
    "除": "div",
    "除以": "div",
    "/": "div",
    "÷": "div",
}


class RuleBasedLLM(LLMProvider):
    """规则驱动的确定性 LLM，支持多工具顺序调用与最终汇总。"""

    def generate(
        self,
        *,
        goal: str,
        history: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        available = {
            schema.get("function", {}).get("name", "") for schema in tool_schemas if schema.get("type") == "function"
        }
        ordered = self._detect_tools(goal, available)
        called = [msg for msg in history if msg.get("role") == "tool"]

        next_tool: str | None = None
        for tool_name in ordered:
            already = sum(1 for msg in called if msg.get("tool_name") == tool_name)
            if already < ordered.count(tool_name):
                next_tool = tool_name
                break

        if next_tool is None:
            answer = self._summarize(goal, called)
            return LLMResponse(thought="已收集所需工具结果，给出回答。", final_answer=answer)

        call = self._build_call(next_tool, goal)
        return LLMResponse(
            thought=f"目标需要 {next_tool}，下一步调用该工具。",
            tool_calls=[call],
        )

    def _detect_tools(self, goal: str, available: set[str]) -> list[str]:
        """按关键词在目标中的首次出现位置排序，得到待调用工具队列。"""
        lowered = goal.lower()
        found: list[tuple[int, str]] = []
        for tool_name, keywords in _TOOL_KEYWORDS.items():
            if tool_name not in available:
                continue
            positions = [lowered.find(keyword.lower()) for keyword in keywords if keyword.lower() in lowered]
            if positions:
                found.append((min(positions), tool_name))
        found.sort(key=lambda item: item[0])
        return [name for _, name in found]

    def _build_call(self, tool_name: str, goal: str) -> ToolCall:
        """为指定工具构造参数（演示 Function Calling 的参数生成）。"""
        if tool_name == "calculator":
            arguments = self._extract_math(goal)
        elif tool_name == "weather":
            city = next((c for c in _CITY_KEYWORDS if c in goal), None)
            if city is None:
                match = re.search(r"([\u4e00-\u9fa5]{2,4})(?:的)?(?:天气|气温)", goal)
                city = match.group(1) if match else "北京"
            arguments = {"city": city}
        elif tool_name == "knowledge_search":
            arguments = {"query": goal, "top_k": 3}
        elif tool_name == "sql_query":
            match = re.search(r"select\s+.+", goal, flags=re.IGNORECASE)
            arguments = {"sql": match.group(0).strip() if match else "SELECT * FROM sales LIMIT 5"}
        else:  # pragma: no cover - 防御性分支，除非注册表含未知工具
            arguments = {}
        return ToolCall(name=tool_name, arguments=arguments)

    def _extract_math(self, goal: str) -> dict[str, Any]:
        """从中文/符号表达式中提取 a、op、b。"""
        # 长词（乘以/除以）必须排在短词前面，否则正则会先匹配短词导致失败
        pattern = r"(\d+(?:\.\d+)?)\s*(加|减|乘以|除以|乘|除|\+|\*|×|÷|/)\s*(\d+(?:\.\d+)?)"
        match = re.search(pattern, goal)
        if not match:
            return {"a": 0, "b": 0, "op": "add"}
        return {
            "a": float(match.group(1)),
            "b": float(match.group(3)),
            "op": _OP_MAP.get(match.group(2), "add"),
        }

    def _summarize(self, goal: str, called: list[dict[str, Any]]) -> str:
        """汇总工具观察为可读答案。"""
        if not called:
            return f"已完成分析（无需工具）：{goal}"
        parts = [f"{msg.get('tool_name', 'tool')}: {msg.get('content', '')}" for msg in called]
        joined = "；".join(parts)
        return f"根据 {len(parts)} 次工具执行结果：{joined}。（本地 mock 演示数据）"
