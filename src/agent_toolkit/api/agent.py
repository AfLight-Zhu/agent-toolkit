"""面向用户的简洁 API：构造默认组件或注入自定义实现。"""

from __future__ import annotations

from ..config import Settings
from ..core.agent import ReActAgent
from ..llm import build_llm
from ..llm.base import LLMProvider
from ..models import AgentResult
from ..tools.builtin import register_default_tools
from ..tools.registry import ToolRegistry


def build_default_registry() -> ToolRegistry:
    """构造含四个演示工具的注册表。"""
    return register_default_tools(ToolRegistry())


def create_agent(
    *,
    settings: Settings | None = None,
    registry: ToolRegistry | None = None,
    llm: LLMProvider | None = None,
) -> ReActAgent:
    """创建 Agent；未注入的组件按配置装配（默认本地规则 LLM，离线可运行）。"""
    settings = settings or Settings()
    registry = registry or build_default_registry()
    llm = llm or build_llm(settings)
    return ReActAgent(llm=llm, registry=registry, settings=settings)


def quick_run(goal: str, **kwargs: object) -> AgentResult:
    """便捷入口：一句话运行 Agent 并返回结果。"""
    return create_agent(**kwargs).run(goal)
