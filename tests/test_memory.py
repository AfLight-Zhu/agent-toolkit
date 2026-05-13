"""记忆模块测试：短期滑窗、长期结构化检索、命中计数与持久化往返。"""

from __future__ import annotations

from agent_toolkit.memory.long_term import LongTermMemory
from agent_toolkit.memory.short_term import ShortTermMemory


def test_short_term_sliding_window() -> None:
    memory = ShortTermMemory(max_messages=3)
    for index in range(5):
        memory.add("user", f"msg-{index}")
    messages = memory.messages()
    assert len(messages) == 3
    assert messages[0]["content"] == "msg-2"
    messages[0]["content"] = "tampered"
    assert memory.messages()[0]["content"] == "msg-2"


def test_long_term_put_get_and_hit_count() -> None:
    memory = LongTermMemory()
    memory.put("pref:lang", "中文", tags=["user", "pref"])
    assert memory.get("pref:lang") == "中文"
    assert memory.get("pref:lang") == "中文"
    assert memory.get("missing") is None
    record = memory._records["pref:lang"]
    assert record.hit_count == 2
    assert record.category == "fact"


def test_long_term_search_and_promote() -> None:
    memory = LongTermMemory()
    memory.promote("calc:1", {"result": 42}, tags=["calculator"])
    hits = memory.search("calculator")
    assert len(hits) == 1
    assert hits[0].category == "tool_result"
    assert len(memory.search("不存在")) == 0


def test_long_term_persist_and_load(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    path = str(tmp_path / "memory.json")
    first = LongTermMemory()
    first.put("k", "v", tags=["t"])
    assert first.persist(path) == path

    second = LongTermMemory(path=path)
    assert len(second) == 1
    assert second.get("k") == "v"
