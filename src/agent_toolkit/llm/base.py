"""LLM 可插拔接口：把 Agent 循环与具体模型供应商解耦。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from ..models import ToolCall


class LLMResponse(BaseModel):
    """一次 LLM 决策输出：可能给出工具调用，也可能直接给最终答案。"""

    thought: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    final_answer: str | None = None


class LLMProvider(ABC):
    """供应商无关的生成接口；测试可注入 mock 实现。"""

    @abstractmethod
    def generate(
        self,
        *,
        goal: str,
        history: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        """根据目标、历史消息与工具 schema 产生下一步动作。"""
