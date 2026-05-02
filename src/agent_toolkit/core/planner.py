"""轻量任务规划器：把目标拆解为有序步骤，供 Agent 循环参考与 Trace 记录。"""

from __future__ import annotations

from ..models import PlanStep

# 与 LLM mock 保持一致的关键词表，避免为演示引入额外模型依赖
_KEYWORDS = {
    "calculator": ("计算", "加", "减", "乘", "除", "+", "*", "×", "÷"),
    "weather": ("天气", "气温"),
    "knowledge_search": ("知识库", "文档", "检索", "查资料"),
    "sql_query": ("sql", "select", "数据库", "数据表", "查询"),
}


class TaskPlanner:
    """基于关键词的确定性规划，演示“先规划再执行”的 Agent 范式。"""

    def plan(self, goal: str, tool_names: list[str]) -> list[PlanStep]:
        """生成步骤队列；无匹配工具时生成单步通用计划。"""
        lowered = goal.lower()
        detected: list[tuple[int, str]] = []
        for tool_name, keywords in _KEYWORDS.items():
            if tool_name not in tool_names:
                continue
            positions = [lowered.find(k.lower()) for k in keywords if k.lower() in lowered]
            if positions:
                detected.append((min(positions), tool_name))
        detected.sort(key=lambda item: item[0])
        tools = [name for _, name in detected]

        steps = [
            PlanStep(order=index, action=f"调用工具 {name} 完成子目标", tool=name)
            for index, name in enumerate(tools, start=1)
        ]
        steps.append(
            PlanStep(
                order=len(steps) + 1,
                action="汇总工具观察并给出最终答案" if tools else f"直接回答：{goal}",
                tool=None,
            )
        )
        return steps
