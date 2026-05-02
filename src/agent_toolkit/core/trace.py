"""执行 Trace：结构化记录规划、决策、工具结果与降级事件，便于复盘与评测。"""

from __future__ import annotations

import time
from typing import Any

from ..models import TraceEvent


class Trace:
    """一次 Agent 运行的可观测事件流。"""

    def __init__(self, goal: str = "") -> None:
        self.goal = goal
        self._events: list[TraceEvent] = []
        self._start = time.monotonic()

    def record(self, event_type: str, message: str, **payload: Any) -> None:
        """追加一个事件。"""
        self._events.append(TraceEvent(event_type=event_type, message=message, payload=payload))

    def events(self) -> list[TraceEvent]:
        """返回事件副本。"""
        return list(self._events)

    def elapsed_ms(self) -> float:
        """返回自创建以来的耗时（毫秒）。"""
        return (time.monotonic() - self._start) * 1000

    def summary(self) -> dict[str, int]:
        """按事件类型统计数量。"""
        counts: dict[str, int] = {}
        for event in self._events:
            counts[event.event_type] = counts.get(event.event_type, 0) + 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        """导出为可序列化字典。"""
        return {
            "goal": self.goal,
            "elapsed_ms": self.elapsed_ms(),
            "events": [event.model_dump() for event in self._events],
        }
