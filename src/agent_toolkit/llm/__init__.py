"""LLM 层：可插拔接口与本地规则 mock 实现。"""

from .base import LLMProvider, LLMResponse
from .mock import RuleBasedLLM

__all__ = ["LLMProvider", "LLMResponse", "RuleBasedLLM"]
