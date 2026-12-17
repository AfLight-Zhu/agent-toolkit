"""配置模块：从环境变量读取并校验，缺失/非法配置启动即报错（fail fast）。"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Agent 运行时配置，环境变量前缀为 ``AGENT_TOOLKIT_``。

    所有预算参数使用 pydantic 约束，非法值在构造阶段即抛错，避免运行到一半才失败。
    """

    model_config = SettingsConfigDict(
        env_prefix="AGENT_TOOLKIT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = Field(default="mock", description="LLM 提供者：mock | openai_compatible")
    llm_model: str = Field(default="gpt-4o-mini", min_length=1, description="模型名（openai_compatible 时生效）")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1", description="OpenAI 兼容网关地址（如 https://api.deepseek.com）"
    )
    llm_api_key: str = Field(default="", description="API Key，仅从环境变量/.env 读取，禁止硬编码")
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0, description="采样温度，工具调用建议 0")
    llm_timeout_seconds: float = Field(default=60.0, gt=0.0, description="单次 LLM 请求超时（秒）")
    max_steps: int = Field(default=10, ge=1, le=100, description="Agent 最大推理步数")
    max_tool_calls: int = Field(default=20, ge=1, le=200, description="单次运行最大工具调用次数")
    timeout_seconds: float = Field(default=30.0, gt=0, description="单次运行总超时（秒）")
    tool_timeout_seconds: float = Field(default=10.0, gt=0, description="单次工具调用超时（秒）")
    max_retries: int = Field(default=2, ge=0, le=5, description="工具失败最大重试次数")
    retry_backoff_seconds: float = Field(default=0.05, ge=0, description="重试指数退避基数（秒）")
    max_short_term_messages: int = Field(default=20, ge=1, description="短期记忆滑窗大小")
    long_term_memory_path: str = Field(
        default=".agent_toolkit/long_term_memory.json", description="长期记忆持久化路径"
    )
    log_level: str = Field(default="INFO", description="日志级别")

    @field_validator("llm_provider")
    @classmethod
    def _validate_provider(cls, value: str) -> str:
        allowed = {"mock", "openai_compatible"}
        if value not in allowed:
            raise ValueError(f"llm_provider 仅支持 {sorted(allowed)}，收到：{value!r}")
        return value

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        if value.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"非法日志级别：{value!r}")
        return value.upper()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """返回进程级单例配置（缓存在首次调用时构造）。"""
    return Settings()
