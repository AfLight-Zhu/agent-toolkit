"""工具注册表：工具发现、参数校验与统一执行入口。"""

from __future__ import annotations

from pydantic import BaseModel

from ..errors import ToolNotFoundError, ToolValidationError
from ..models import ToolCall
from .base import BaseTool


class ToolRegistry:
    """以名称为键的工具容器，供 LLM 暴露 schema 并执行调用。"""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """注册单个工具；空名称或重复名称直接拒绝。"""
        if not tool.name:
            raise ToolValidationError("<unnamed>", "工具缺少 name 属性")
        if tool.name in self._tools:
            raise ToolValidationError(tool.name, "工具重复注册")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        """按名称取工具，未注册抛 ToolNotFoundError。"""
        try:
            return self._tools[name]
        except KeyError as exc:
            raise ToolNotFoundError(name) from exc

    def names(self) -> list[str]:
        """返回已注册工具名列表。"""
        return list(self._tools)

    def schemas(self) -> list[dict]:
        """导出全部工具的 OpenAI Function Calling schema。"""
        return [tool.schema().to_openai_schema() for tool in self._tools.values()]

    def validate_call(self, call: ToolCall) -> BaseModel:
        """校验一次调用的参数，不执行。"""
        return self.get(call.name).validate(call.arguments)

    def execute(self, call: ToolCall) -> object:
        """校验并执行一次工具调用。"""
        return self.get(call.name).execute(call.arguments)
