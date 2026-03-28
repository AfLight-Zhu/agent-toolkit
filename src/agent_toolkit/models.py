"""核心数据模型（pydantic v2），贯穿 LLM、工具、记忆与 Agent 循环。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> str:
    """返回 UTC ISO8601 时间戳（毫秒精度）。"""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_call_id() -> str:
    """生成工具调用唯一 ID。"""
    return f"call_{uuid.uuid4().hex[:10]}"


class ToolParameter(BaseModel):
    """单个工具参数的 JSON Schema 描述。"""

    name: str
    type: str = "string"
    description: str = ""
    required: bool = True
    enum: list[str] | None = None


class ToolSchema(BaseModel):
    """工具描述，可导出为 OpenAI Function Calling 兼容结构。"""

    name: str
    description: str
    parameters: list[ToolParameter] = Field(default_factory=list)

    def to_openai_schema(self) -> dict[str, Any]:
        """导出为 ``{"type": "function", "function": {...}}`` 结构。"""
        properties: dict[str, Any] = {}
        required: list[str] = []
        for param in self.parameters:
            item: dict[str, Any] = {"type": param.type, "description": param.description}
            if param.enum:
                item["enum"] = param.enum
            properties[param.name] = item
            if param.required:
                required.append(param.name)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {"type": "object", "properties": properties, "required": required},
            },
        }


class ToolCall(BaseModel):
    """LLM 发起的一次工具调用请求。"""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    call_id: str = Field(default_factory=new_call_id)


class ToolResult(BaseModel):
    """工具执行结果，含重试次数与降级标记，供 Trace 与 Agent 观察。"""

    call_id: str
    name: str
    success: bool
    output: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    attempts: int = 1
    degraded: bool = False

    @property
    def observation(self) -> str:
        """给 LLM 观察的文本：成功取输出，失败取错误。"""
        return str(self.output) if self.success else f"ERROR: {self.error}"


class AgentStep(BaseModel):
    """Agent 循环中的一步（思考 → 工具调用 → 观察，或最终回答）。"""

    step: int
    thought: str = ""
    tool_call: ToolCall | None = None
    tool_result: ToolResult | None = None
    observation: str = ""
    final_answer: str | None = None
    timestamp: str = Field(default_factory=utc_now)


class AgentResult(BaseModel):
    """一次 Agent 运行的完整结果。"""

    goal: str
    answer: str
    success: bool
    steps: list[AgentStep] = Field(default_factory=list)
    error: str | None = None
    total_latency_ms: float = 0.0
    tool_calls_count: int = 0

    def summary(self) -> str:
        """返回一行式摘要，便于日志与演示输出。"""
        return (
            f"success={self.success} steps={len(self.steps)} "
            f"tool_calls={self.tool_calls_count} latency={self.total_latency_ms:.1f}ms"
        )


class TraceEvent(BaseModel):
    """可观测执行轨迹中的单个事件。"""

    event_type: str
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=utc_now)


class PlanStep(BaseModel):
    """任务规划中的一个步骤。"""

    order: int
    action: str
    tool: str | None = None
