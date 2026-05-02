"""工具执行器：超时控制、指数退避重试与失败降级。

设计要点：
- 超时用线程池 + Future.result(timeout) 实现，避免工具阻塞拖垮整个 Agent；
- 只有 retriable=True 的 ToolExecutionError 才重试，语义错误/安全拒绝立即失败；
- 失败不直接抛给上层，而是降级为结构化 ToolResult，让 Agent 循环可继续并留痕。
"""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError

from ..config import Settings
from ..errors import ToolExecutionError, ToolTimeoutError, ToolValidationError
from ..models import ToolCall, ToolResult
from ..tools.registry import ToolRegistry
from .trace import Trace


class ToolExecutor:
    """带预算与 Trace 的工具执行器。"""

    def __init__(self, registry: ToolRegistry, settings: Settings, trace: Trace) -> None:
        self.registry = registry
        self.settings = settings
        self.trace = trace

    def execute(self, call: ToolCall) -> ToolResult:
        """执行工具调用，返回结构化结果（失败时 degraded=True）。"""
        start = time.monotonic()
        attempts = 0
        last_error = ""
        result: ToolResult | None = None

        while attempts < self.settings.max_retries + 1:
            attempts += 1
            try:
                output = self._invoke_with_timeout(call, self.settings.tool_timeout_seconds)
                result = ToolResult(
                    call_id=call.call_id,
                    name=call.name,
                    success=True,
                    output=output,
                    latency_ms=(time.monotonic() - start) * 1000,
                    attempts=attempts,
                )
                self.trace.record(
                    "tool_success",
                    f"工具 {call.name} 执行成功",
                    call_id=call.call_id,
                    attempt=attempts,
                )
                break

            except ToolTimeoutError as exc:
                last_error = str(exc)
                self.trace.record("tool_timeout", last_error, call_id=call.call_id, attempt=attempts)
                break

            except ToolValidationError as exc:
                last_error = str(exc)
                self.trace.record("tool_validation_error", last_error, call_id=call.call_id, attempt=attempts)
                break

            except ToolExecutionError as exc:
                last_error = str(exc)
                self.trace.record("tool_error", last_error, call_id=call.call_id, attempt=attempts)
                if not exc.retriable:
                    break
                if attempts <= self.settings.max_retries:
                    time.sleep(self.settings.retry_backoff_seconds * (2 ** (attempts - 1)))
                    continue
                break

            except Exception as exc:  # 兜底：任何未预期异常也降级，不中断 Agent
                last_error = f"未预期异常：{type(exc).__name__}: {exc}"
                self.trace.record("tool_unexpected_error", last_error, call_id=call.call_id, attempt=attempts)
                break

        if result is None:
            result = ToolResult(
                call_id=call.call_id,
                name=call.name,
                success=False,
                error=last_error,
                latency_ms=(time.monotonic() - start) * 1000,
                attempts=attempts,
                degraded=True,
            )
            self.trace.record(
                "tool_degraded",
                f"工具 {call.name} 降级返回错误结果",
                call_id=call.call_id,
                error=last_error,
            )
        return result

    def _invoke_with_timeout(self, call: ToolCall, timeout: float) -> object:
        """在独立线程执行工具并施加超时；超时后不等待线程结束。"""
        executor = ThreadPoolExecutor(max_workers=1)
        future: Future = executor.submit(self.registry.execute, call)
        try:
            return future.result(timeout=timeout)
        except FutureTimeoutError as exc:
            future.cancel()
            raise ToolTimeoutError(call.name, timeout) from exc
        finally:
            # wait=False 避免超时工具继续阻塞主流程（超时线程会在结束后自行退出）
            executor.shutdown(wait=False)
