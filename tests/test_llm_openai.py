"""OpenAI 兼容 Function Calling 客户端测试（mock HTTP，离线）。"""

from __future__ import annotations

import json
from typing import Any

import pytest

from agent_toolkit.config import Settings
from agent_toolkit.errors import ConfigurationError, LLMError
from agent_toolkit.llm import OpenAICompatibleLLM, RuleBasedLLM, build_llm
from agent_toolkit.llm.openai_compat import _history_to_messages
from agent_toolkit.models import new_call_id


class _FakeResp:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResp:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def _tool_schema() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "四则运算",
                "parameters": {
                    "type": "object",
                    "properties": {"a": {"type": "number"}, "b": {"type": "number"}, "op": {"type": "string"}},
                    "required": ["a", "b", "op"],
                },
            },
        }
    ]


def test_tool_call_is_parsed_from_function_calling(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResp:
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "需要先计算。",
                            "tool_calls": [
                                {
                                    "id": "call_abc",
                                    "type": "function",
                                    "function": {
                                        "name": "calculator",
                                        "arguments": '{"a": 12, "b": 5, "op": "mul"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    llm = OpenAICompatibleLLM(
        model="deepseek-chat", api_key="sk-test", base_url="https://api.deepseek.com/"
    )
    resp = llm.generate(goal="计算 12 乘以 5", history=[], tool_schemas=_tool_schema())

    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["auth"] == "Bearer sk-test"
    body = captured["body"]
    assert body["model"] == "deepseek-chat"
    assert body["tools"] == _tool_schema()
    assert body["tool_choice"] == "auto"
    assert resp.thought == "需要先计算。"
    assert resp.final_answer is None
    assert len(resp.tool_calls) == 1
    call = resp.tool_calls[0]
    assert call.name == "calculator"
    assert call.arguments == {"a": 12, "b": 5, "op": "mul"}
    assert call.call_id == "call_abc"


def test_plain_content_becomes_final_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=0: _FakeResp({"choices": [{"message": {"content": "结果是 60"}}]}),
    )
    llm = OpenAICompatibleLLM(model="deepseek-chat", api_key="sk-test")
    resp = llm.generate(goal="继续", history=[], tool_schemas=[])
    assert resp.final_answer == "结果是 60"
    assert resp.tool_calls == []


def test_history_is_serialized_into_messages() -> None:
    history = [
        {"role": "assistant", "content": "先计算"},
        {"role": "tool", "tool_name": "calculator", "content": "60", "success": True},
    ]
    messages = _history_to_messages("计算 12 乘以 5", history)
    assert messages[0]["role"] == "system"
    assert messages[1]["content"] == "目标：计算 12 乘以 5"
    assert messages[2] == {"role": "assistant", "content": "先计算"}
    assert messages[3]["role"] == "user"
    assert "calculator" in messages[3]["content"] and "60" in messages[3]["content"]


def test_malformed_tool_arguments_raise_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {"id": "x", "function": {"name": "calculator", "arguments": "{not json"}}
                    ],
                }
            }
        ]
    }
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=0: _FakeResp(bad))
    llm = OpenAICompatibleLLM(model="deepseek-chat", api_key="sk-test")
    with pytest.raises(LLMError):
        llm.generate(goal="g", history=[], tool_schemas=_tool_schema())


def test_gateway_failure_raises_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(req: Any, timeout: float = 0) -> Any:
        raise TimeoutError("timed out")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    llm = OpenAICompatibleLLM(model="deepseek-chat", api_key="sk-test")
    with pytest.raises(LLMError):
        llm.generate(goal="g", history=[], tool_schemas=[])


def test_build_llm_selects_and_validates() -> None:
    assert isinstance(build_llm(Settings(llm_provider="mock")), RuleBasedLLM)
    llm = build_llm(
        Settings(
            llm_provider="openai_compatible",
            llm_model="deepseek-chat",
            llm_base_url="https://api.deepseek.com",
            llm_api_key="sk-test",
        )
    )
    assert isinstance(llm, OpenAICompatibleLLM)
    with pytest.raises(ConfigurationError):
        build_llm(Settings(llm_provider="openai_compatible", llm_model="deepseek-chat"))


def test_missing_tool_call_id_is_generated(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "calculator", "arguments": {"a": 1, "b": 2, "op": "add"}}}
                    ],
                }
            }
        ]
    }
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=0: _FakeResp(payload))
    llm = OpenAICompatibleLLM(model="deepseek-chat", api_key="sk-test")
    resp = llm.generate(goal="g", history=[], tool_schemas=_tool_schema())
    assert resp.tool_calls[0].arguments == {"a": 1, "b": 2, "op": "add"}
    assert resp.tool_calls[0].call_id != new_call_id()  # 自动生成且非空
    assert resp.tool_calls[0].call_id.startswith("call_")
