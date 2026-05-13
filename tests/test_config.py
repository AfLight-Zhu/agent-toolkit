"""配置模块测试：默认值、环境变量覆盖与非法值快速失败。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from agent_toolkit.config import Settings


def test_default_settings_are_valid() -> None:
    settings = Settings()
    assert settings.llm_provider == "mock"
    assert 1 <= settings.max_steps <= 100
    assert settings.max_retries >= 0
    assert settings.timeout_seconds > 0


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_TOOLKIT_MAX_STEPS", "7")
    monkeypatch.setenv("AGENT_TOOLKIT_LLM_PROVIDER", "openai_compatible")
    settings = Settings()
    assert settings.max_steps == 7
    assert settings.llm_provider == "openai_compatible"


@pytest.mark.parametrize(
    ("field", "value"),
    [("max_steps", 0), ("timeout_seconds", -1), ("llm_provider", "unknown"), ("log_level", "verbose")],
)
def test_invalid_settings_fail_fast(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings(**{field: value})
