"""ReAct Agent 循环：思考 → 工具调用 → 观察，直到得出答案或预算耗尽。

预算守卫包含四层：最大步数、最大工具调用数、全局超时、重复调用检测。
任何一层触发都会终止循环并返回结构化错误，而非无限调用。
"""

from __future__ import annotations

import json
import time
from typing import Any

from ..config import Settings
from ..errors import BudgetExceededError, ToolNotFoundError, ToolValidationError
from ..llm.base import LLMProvider
from ..memory.long_term import LongTermMemory
from ..memory.short_term import ShortTermMemory
from ..models import AgentResult, AgentStep
from ..tools.registry import ToolRegistry
from .executor import ToolExecutor
from .planner import TaskPlanner
from .trace import Trace

MAX_REPEATED_CALL = 2


class ReActAgent:
    """把 LLM、工具、记忆与执行器编排为可运行的 Agent。"""

    def __init__(
        self,
        *,
        llm: LLMProvider,
        registry: ToolRegistry,
        settings: Settings,
        short_memory: ShortTermMemory | None = None,
        long_memory: LongTermMemory | None = None,
        trace: Trace | None = None,
        executor: ToolExecutor | None = None,
        planner: TaskPlanner | None = None,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.settings = settings
        # 注意：ShortTermMemory/LongTermMemory 的空实例因 __len__==0 会被判为 falsy，
        # 必须用 is not None 判断，否则用户注入的空记忆会被意外替换。
        self.short_memory = (
            short_memory if short_memory is not None else ShortTermMemory(settings.max_short_term_messages)
        )
        self.long_memory = long_memory if long_memory is not None else LongTermMemory()
        self.trace = trace if trace is not None else Trace()
        self.executor = (
            executor if executor is not None else ToolExecutor(registry, settings, self.trace)
        )
        self.planner = planner if planner is not None else TaskPlanner()

    def run(self, goal: str) -> AgentResult:
        """执行目标并返回完整结果（含步骤、Trace 摘要与延迟）。"""
        self.trace.goal = goal
        self.trace.record("agent_start", f"开始执行目标：{goal}")
        plan = self.planner.plan(goal, self.registry.names())
        self.trace.record(
            "plan_created",
            f"规划生成 {len(plan)} 步",
            steps=[step.model_dump() for step in plan],
        )

        start = time.monotonic()
        steps: list[AgentStep] = []
        tool_calls_count = 0
        seen_signatures: dict[str, int] = {}
        answer = ""
        success = False
        error: str | None = None

        try:
            for step_index in range(1, self.settings.max_steps + 1):
                self._check_budget(start, tool_calls_count)

                history = self.short_memory.messages()
                response = self.llm.generate(
                    goal=goal,
                    history=history,
                    tool_schemas=self.registry.schemas(),
                )
                self.trace.record(
                    "llm_response",
                    response.thought or "LLM 产生响应",
                    has_tool=bool(response.tool_calls),
                    has_final=response.final_answer is not None,
                )

                if response.final_answer is not None:
                    answer = response.final_answer
                    steps.append(
                        AgentStep(step=step_index, thought=response.thought, final_answer=answer)
                    )
                    self.short_memory.add("assistant", answer)
                    success = True
                    self.trace.record("agent_finish", "Agent 完成并给出答案")
                    break

                if not response.tool_calls:
                    # LLM 既未给答案也未请求工具：正常收敛，避免空转
                    answer = response.thought or "（无可用结论）"
                    steps.append(
                        AgentStep(step=step_index, thought=response.thought, final_answer=answer)
                    )
                    success = True
                    self.trace.record("agent_finish", "LLM 未请求工具，收敛结束")
                    break

                for call in response.tool_calls:
                    tool_calls_count += 1
                    signature = self._signature(call)
                    seen_signatures[signature] = seen_signatures.get(signature, 0) + 1
                    if seen_signatures[signature] > MAX_REPEATED_CALL:
                        self.trace.record(
                            "loop_detected",
                            f"检测到工具 {call.name} 重复调用，终止循环",
                            signature=signature,
                        )
                        raise BudgetExceededError(f"检测到重复工具调用：{call.name}")

                    try:
                        self.registry.validate_call(call)
                    except ToolNotFoundError:
                        # 未注册工具交给执行器统一降级，保留结构化 ToolResult
                        pass
                    except ToolValidationError as exc:
                        # 参数错误反馈给 LLM，让其修正而非直接崩溃
                        self.trace.record("call_validation_failed", str(exc), call_id=call.call_id)
                        self.short_memory.add(
                            "tool",
                            f"参数校验失败：{exc}",
                            tool_name=call.name,
                            tool_call_id=call.call_id,
                            success=False,
                        )
                        continue

                    result = self.executor.execute(call)
                    steps.append(
                        AgentStep(
                            step=step_index,
                            thought=response.thought,
                            tool_call=call,
                            tool_result=result,
                            observation=result.observation,
                        )
                    )
                    self.short_memory.add(
                        "tool",
                        result.observation,
                        tool_name=call.name,
                        tool_call_id=call.call_id,
                        success=result.success,
                    )
                    self._promote_to_long_term(call, result)
            else:
                raise BudgetExceededError(f"达到最大步数 {self.settings.max_steps}")

        except BudgetExceededError as exc:
            error = str(exc)
            answer = answer or f"任务未完成：{error}"
            self.trace.record("budget_exceeded", error)

        return AgentResult(
            goal=goal,
            answer=answer,
            success=success,
            steps=steps,
            error=error,
            total_latency_ms=(time.monotonic() - start) * 1000,
            tool_calls_count=tool_calls_count,
        )

    def _check_budget(self, start: float, tool_calls_count: int) -> None:
        """每步开始前检查全局超时与工具调用上限。"""
        elapsed = time.monotonic() - start
        if elapsed > self.settings.timeout_seconds:
            raise BudgetExceededError(
                f"总耗时 {elapsed:.2f}s 超过上限 {self.settings.timeout_seconds}s"
            )
        if tool_calls_count >= self.settings.max_tool_calls:
            raise BudgetExceededError(
                f"工具调用次数达到上限 {self.settings.max_tool_calls}"
            )

    @staticmethod
    def _signature(call: Any) -> str:
        """工具名 + 规范化参数组成签名，用于重复调用检测。"""
        return f"{call.name}:{json.dumps(call.arguments, sort_keys=True, ensure_ascii=False)}"

    def _promote_to_long_term(self, call: Any, result: Any) -> None:
        """把成功的工具观察沉淀为长期结构化记忆，演示短期→长期扩展。"""
        if result.success:
            self.long_memory.promote(
                key=f"{call.name}:{call.call_id}",
                value=result.output,
                tags=[call.name],
            )
