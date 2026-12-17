"""实用脚本：批量运行演示目标并导出 JSON Trace（便于评测/复盘）。

运行：python scripts/run_demo.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# 免安装直接运行：把 src/ 加入模块搜索路径（等价于 pip install -e .）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_toolkit import create_agent  # noqa: E402

GOALS = [
    "计算 9 乘以 8",
    "北京天气怎么样",
    "检索 Function Calling 的文档",
    "查询数据表里的销售记录",
    "计算 1+2 然后查询华东区销售",
]


def main() -> None:
    all_traces = []
    for goal in GOALS:
        agent = create_agent()
        result = agent.run(goal)
        trace_data = agent.trace.to_dict()
        trace_data["result"] = {
            "goal": goal,
            "success": result.success,
            "answer": result.answer,
            "tool_calls_count": result.tool_calls_count,
        }
        all_traces.append(trace_data)
        print(f"[{'OK' if result.success else 'FAIL'}] {goal} -> {result.summary()}")

    print("\n===== Trace JSON（第一个目标） =====")
    print(json.dumps(all_traces[0], ensure_ascii=False, indent=2)[:2500])


if __name__ == "__main__":
    main()
