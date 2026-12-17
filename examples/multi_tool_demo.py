"""示例 2：多工具编排 + 长期记忆持久化 + Trace 导出（本地 mock，无网络）。

运行：python examples/multi_tool_demo.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# 免安装直接运行：把 src/ 加入模块搜索路径（等价于 pip install -e .）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_toolkit import create_agent  # noqa: E402
from agent_toolkit.memory.long_term import LongTermMemory  # noqa: E402


def main() -> None:
    long_memory = LongTermMemory()
    agent = create_agent()
    # 注入预先构造的长期记忆（空实例不会被默认实现覆盖）
    agent.long_memory = long_memory

    goal = "计算 3+4 然后查询华东区销售"
    result = agent.run(goal)

    print(f"目标: {goal}")
    print(f"是否成功: {result.success}")
    print(f"工具调用次数: {result.tool_calls_count}")
    print(f"答案: {result.answer}\n")

    print("执行轨迹（节选）:")
    for event in agent.trace.events():
        print(f"  [{event.event_type}] {event.message}")

    print(f"\n长期记忆条数: {len(long_memory)}")
    with tempfile.TemporaryDirectory() as tmp_dir:
        path = str(Path(tmp_dir) / "memory.json")
        long_memory.persist(path)
        loaded = LongTermMemory(path=path)
        print(f"持久化后重新加载: {len(loaded)} 条")
        first_record = json.loads(Path(path).read_text(encoding="utf-8"))[0]
        print(f"JSON 片段: {json.dumps(first_record, ensure_ascii=False)[:120]} ...")


if __name__ == "__main__":
    main()
