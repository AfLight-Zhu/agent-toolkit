"""短期记忆：固定容量的消息滑窗，存储当前一轮 Agent 的对话与观察。"""

from __future__ import annotations

from typing import Any


class ShortTermMemory:
    """进出队列式短期记忆，超出容量自动丢弃最早消息。"""

    def __init__(self, max_messages: int = 20) -> None:
        if max_messages < 1:
            raise ValueError("max_messages 必须 >= 1")
        self.max_messages = max_messages
        self._messages: list[dict[str, Any]] = []

    def add(self, role: str, content: str, **meta: Any) -> None:
        """追加一条消息，可携带 tool_name 等元数据。"""
        self._messages.append({"role": role, "content": content, **meta})
        if len(self._messages) > self.max_messages:
            self._messages = self._messages[-self.max_messages :]

    def messages(self) -> list[dict[str, Any]]:
        """返回消息副本，避免外部修改内部状态。"""
        return [dict(msg) for msg in self._messages]

    def clear(self) -> None:
        """清空短期记忆。"""
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)
