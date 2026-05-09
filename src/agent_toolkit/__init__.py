"""agent-toolkit：轻量多工具 Agent 编排框架。

导出高层 API，用户通常只需：

    from agent_toolkit import quick_run
    result = quick_run("计算 12 乘以 5")
"""

from .api.agent import build_default_registry, create_agent, quick_run
from .config import Settings
from .core.agent import ReActAgent
from .models import AgentResult

__version__ = "0.3.0"

__all__ = [
    "AgentResult",
    "ReActAgent",
    "Settings",
    "__version__",
    "build_default_registry",
    "create_agent",
    "quick_run",
]
