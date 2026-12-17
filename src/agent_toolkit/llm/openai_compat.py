"""OpenAI 兼容 Chat Completions + Function Calling 客户端（真实 LLM 接入，仅用标准库）。

适用于 DeepSeek / OpenAI / 任意兼容网关：在 ``.env`` 或环境变量设置
``AGENT_TOOLKIT_LLM_PROVIDER=openai_compatible``、``AGENT_TOOLKIT_LLM_BASE_URL``、
``AGENT_TOOLKIT_LLM_MODEL``、``AGENT_TOOLKIT_LLM_API_KEY`` 即启用。

设计要点：
  * 与 ``RuleBasedLLM`` 实现同一 :class:`agent_toolkit.llm.base.LLMProvider` 协议，Agent 循环零改动；
  * 工具 schema 直接来自注册表导出的 OpenAI Function Calling 结构；
  * 模型返回的 tool_calls 仅作为「调用请求」，参数仍需经注册表校验、执行器超时/重试/降级；
  * 当网关不支持原生 tool_calls 时，也容忍模型把工具调用写在文本里（降级为无工具回答，不崩溃）。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from ..errors import ConfigurationError, LLMError
from ..models import ToolCall, new_call_id
from .base import LLMProvider, LLMResponse

_SYSTEM_PROMPT = (
    "你是一个会使用工具的 AI 助手。根据用户目标，优先调用合适的工具获取真实数据，"
    "再基于工具结果用简洁中文回答。\n"
    "规则：\n"
    "1. 需要计算、查天气、检索知识库、查数据库时必须调用对应工具，不要凭空编造结果；\n"
    "2. 同一工具已返回结果后不要重复调用，直接总结作答；\n"
    "3. 只使用已提供的工具，参数必须符合工具的参数 schema。"
)


def _history_to_messages(goal: str, history: list[dict[str, Any]]) -> list[dict[str, str]]:
    """把 Agent 短期记忆里的消息转换为 Chat Completions 消息列表。

    短期记忆中的工具观察使用 ``role="tool"``（带 ``tool_name``），但缺少原生
    tool_calls 配对，因此序列化为 ``user`` 侧的工具结果文本，兼容任意网关。
    """
    messages: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM_PROMPT}]
    messages.append({"role": "user", "content": f"目标：{goal}"})
    for item in history:
        role = str(item.get("role", "user"))
        content = str(item.get("content", ""))
        if role == "tool" or item.get("tool_name"):
            name = item.get("tool_name", "tool")
            messages.append({"role": "user", "content": f"[工具 {name} 的执行结果]\n{content}"})
        elif role == "assistant":
            messages.append({"role": "assistant", "content": content})
        else:
            messages.append({"role": "user", "content": content})
    return messages


class OpenAICompatibleLLM(LLMProvider):
    """调用 ``{base_url}/chat/completions`` 的真实 Function Calling 实现。"""

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str = "https://api.deepseek.com",
        temperature: float = 0.0,
        timeout_s: float = 30.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ConfigurationError("OpenAICompatibleLLM 需要非空 api_key")
        if not model or not model.strip():
            raise ConfigurationError("OpenAICompatibleLLM 需要非空 model")
        self.model = model.strip()
        self._api_key = api_key.strip()
        self._base_url = (base_url or "https://api.deepseek.com").rstrip("/")
        self.temperature = temperature
        self.timeout_s = timeout_s

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self._base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"LLM 网关请求失败: {exc}") from exc
        except ValueError as exc:
            raise LLMError(f"LLM 网关响应不是合法 JSON: {exc}") from exc

    def generate(
        self,
        *,
        goal: str,
        history: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": _history_to_messages(goal, history),
            "temperature": self.temperature,
        }
        if tool_schemas:
            payload["tools"] = tool_schemas
            payload["tool_choice"] = "auto"

        data = self._post(payload)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"LLM 网关响应缺少 choices[0].message: {exc}") from exc

        content = message.get("content") or ""
        if not isinstance(content, str):
            content = str(content)
        thought = content.strip()

        raw_calls = message.get("tool_calls") or []
        if not isinstance(raw_calls, list):
            raw_calls = []
        calls: list[ToolCall] = []
        for raw in raw_calls:
            if not isinstance(raw, dict):
                continue
            fn = raw.get("function") or {}
            name = str(fn.get("name") or "").strip()
            if not name:
                raise LLMError("LLM 返回的 tool_call 缺少 function.name")
            raw_args = fn.get("arguments")
            if isinstance(raw_args, str):
                try:
                    arguments = json.loads(raw_args) if raw_args.strip() else {}
                except json.JSONDecodeError as exc:
                    raise LLMError(f"工具 {name} 的参数不是合法 JSON: {raw_args[:80]!r}") from exc
            elif isinstance(raw_args, dict):
                arguments = raw_args
            else:
                arguments = {}
            if not isinstance(arguments, dict):
                raise LLMError(f"工具 {name} 的参数必须是 JSON 对象")
            calls.append(
                ToolCall(
                    name=name,
                    arguments=arguments,
                    call_id=str(raw.get("id") or new_call_id()),
                )
            )

        if calls:
            return LLMResponse(thought=thought, tool_calls=calls)
        if thought:
            return LLMResponse(thought="模型直接给出回答。", final_answer=thought)
        raise LLMError("LLM 既未返回工具调用，也未返回回答内容")
