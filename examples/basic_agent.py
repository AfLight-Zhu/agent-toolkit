"""示例 1：最小可运行 Agent —— 单工具 Function Calling 全流程。

运行：python examples/basic_agent.py
"""

from __future__ import annotations

from agent_toolkit import create_agent, quick_run


def main() -> None:
    goal = "计算 12 乘以 5"
    result = quick_run(goal)
    print(f"目标: {goal}")
    print(f"结果: {result.answer}")
    print(f"摘要: {result.summary()}")

    agent = create_agent()
    traced = agent.run("上海天气怎么样")
    print("\n执行轨迹事件统计:")
    for event_type, count in sorted(agent.trace.summary().items()):
        print(f"  {event_type}: {count}")
    for step in traced.steps:
        if step.tool_call:
            print(f"  步骤{step.step} 调用 {step.tool_call.name}{step.tool_call.arguments}")
    print(f"答案: {traced.answer}")


if __name__ == "__main__":
    main()
