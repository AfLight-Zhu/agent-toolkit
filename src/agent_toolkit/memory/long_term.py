"""长期结构化记忆：带 key、分类、标签与命中计数的可持久化记忆库。

演示短期对话如何沉淀为可跨会话复用的结构化记忆。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ..errors import MemoryError
from ..models import utc_now


class MemoryRecord(BaseModel):
    """一条长期记忆记录。"""

    key: str
    value: Any
    category: str = "fact"
    tags: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)
    hit_count: int = 0


class LongTermMemory:
    """以 key 索引的结构化记忆，支持标签/关键词检索与 JSON 持久化。"""

    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self._records: dict[str, MemoryRecord] = {}
        if path and os.path.exists(path):
            self.load()

    def put(
        self,
        key: str,
        value: Any,
        *,
        category: str = "fact",
        tags: list[str] | None = None,
    ) -> MemoryRecord:
        """写入或覆盖一条记忆。"""
        record = MemoryRecord(key=key, value=value, category=category, tags=tags or [])
        self._records[key] = record
        return record

    def get(self, key: str) -> Any | None:
        """按 key 读取，命中后累计 hit_count。"""
        record = self._records.get(key)
        if record is None:
            return None
        record.hit_count += 1
        return record.value

    def search(self, query: str) -> list[MemoryRecord]:
        """按 key / 分类 / 标签 / 值文本做包含匹配，返回全部命中记录。"""
        lowered = query.lower()
        results: list[MemoryRecord] = []
        for record in self._records.values():
            haystack = " ".join(
                [record.key, record.category, *record.tags, str(record.value)]
            ).lower()
            if lowered in haystack:
                results.append(record)
        return results

    def promote(self, key: str, value: Any, *, tags: list[str] | None = None) -> MemoryRecord:
        """把短期观察沉淀为长期记忆（category=tool_result）。"""
        return self.put(key, value, category="tool_result", tags=tags or [])

    def persist(self, path: str | None = None) -> str | None:
        """持久化到 JSON 文件；未指定路径时抛 MemoryError。"""
        target = path or self.path
        if not target:
            raise MemoryError("持久化失败：未指定记忆文件路径")
        try:
            file_path = Path(target)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            payload = [record.model_dump() for record in self._records.values()]
            file_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            raise MemoryError(f"写入记忆文件失败：{exc}") from exc
        self.path = target
        return target

    def load(self, path: str | None = None) -> int:
        """从 JSON 文件加载记忆，返回加载条数。"""
        target = path or self.path
        if not target or not os.path.exists(target):
            return 0
        try:
            payload = json.loads(Path(target).read_text(encoding="utf-8"))
            self._records = {item["key"]: MemoryRecord.model_validate(item) for item in payload}
        except (OSError, ValueError, KeyError) as exc:
            raise MemoryError(f"读取记忆文件失败：{exc}") from exc
        self.path = target
        return len(self._records)

    def __len__(self) -> int:
        return len(self._records)
