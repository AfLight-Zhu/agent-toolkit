"""LLM 层：可插拔接口、本地规则 mock 与 OpenAI 兼容真实实现。"""

from ..config import Settings
from ..errors import ConfigurationError
from .base import LLMProvider, LLMResponse
from .mock import RuleBasedLLM
from .openai_compat import OpenAICompatibleLLM


def build_llm(settings: Settings) -> LLMProvider:
    """按配置构造 LLM：mock（默认离线）或 openai_compatible（真实网关）。"""
    if settings.llm_provider == "mock":
        return RuleBasedLLM()
    if not settings.llm_api_key.strip():
        raise ConfigurationError(
            "llm_provider=openai_compatible 时必须设置 AGENT_TOOLKIT_LLM_API_KEY（写入 .env 或环境变量）"
        )
    return OpenAICompatibleLLM(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=settings.llm_temperature,
        timeout_s=settings.llm_timeout_seconds,
    )


__all__ = ["LLMProvider", "LLMResponse", "OpenAICompatibleLLM", "RuleBasedLLM", "build_llm"]
