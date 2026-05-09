"""高层 API 层：一行代码创建并运行 Agent。"""

from .agent import build_default_registry, create_agent, quick_run

__all__ = ["build_default_registry", "create_agent", "quick_run"]
