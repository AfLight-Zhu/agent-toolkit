"""pytest 公共 fixture：全部使用本地实现，无外部网络/LLM 依赖。"""

from __future__ import annotations

import pytest

from agent_toolkit.config import Settings
from agent_toolkit.core.agent import ReActAgent
from agent_toolkit.llm.mock import RuleBasedLLM
from agent_toolkit.tools.builtin import register_default_tools
from agent_toolkit.tools.registry import ToolRegistry


@pytest.fixture
def settings() -> Settings:
    """测试用紧凑预算配置，避免拖慢测试。"""
    return Settings(
        max_steps=6,
        max_tool_calls=10,
        timeout_seconds=5.0,
        tool_timeout_seconds=2.0,
        max_retries=1,
        retry_backoff_seconds=0.0,
    )


@pytest.fixture
def registry() -> ToolRegistry:
    """注册了四个演示工具注册表。"""
    return register_default_tools(ToolRegistry())


@pytest.fixture
def agent(settings: Settings, registry: ToolRegistry) -> ReActAgent:
    """使用本地规则 LLM 的 Agent 实例。"""
    return ReActAgent(llm=RuleBasedLLM(), registry=registry, settings=settings)
