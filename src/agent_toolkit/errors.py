"""类型化异常体系：便于上层按错误类型做降级、重试与可观测记录。"""

from __future__ import annotations


class AgentToolkitError(Exception):
    """所有领域异常基类，携带稳定的错误码。"""

    code = "INTERNAL"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class ConfigurationError(AgentToolkitError):
    """配置缺失或非法。"""

    code = "CONFIG"


class ToolNotFoundError(AgentToolkitError):
    """请求的工具未在注册表中。"""

    code = "TOOL_NOT_FOUND"

    def __init__(self, name: str) -> None:
        super().__init__(f"工具未注册：{name}")
        self.name = name


class ToolValidationError(AgentToolkitError):
    """工具参数校验失败（Function Calling 参数非法）。"""

    code = "TOOL_VALIDATION"

    def __init__(self, name: str, detail: str) -> None:
        super().__init__(f"工具 {name!r} 参数校验失败：{detail}")
        self.name = name
        self.detail = detail


class ToolExecutionError(AgentToolkitError):
    """工具运行期错误。retriable=False 表示不应重试（如参数语义错误、安全拒绝）。"""

    code = "TOOL_EXECUTION"

    def __init__(self, name: str, detail: str, *, retriable: bool = True) -> None:
        super().__init__(f"工具 {name!r} 执行失败：{detail}")
        self.name = name
        self.retriable = retriable


class ToolTimeoutError(AgentToolkitError):
    """工具调用超时。"""

    code = "TOOL_TIMEOUT"

    def __init__(self, name: str, timeout: float) -> None:
        super().__init__(f"工具 {name!r} 调用超时（{timeout}s）")
        self.name = name
        self.timeout = timeout


class BudgetExceededError(AgentToolkitError):
    """Agent 预算耗尽：最大步数 / 调用数 / 全局超时 / 死循环。"""

    code = "BUDGET_EXCEEDED"


class LLMError(AgentToolkitError):
    """LLM 接口调用失败。"""

    code = "LLM_ERROR"


class MemoryError(AgentToolkitError):
    """记忆读写失败。"""

    code = "MEMORY_ERROR"
