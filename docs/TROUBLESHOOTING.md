# 常见问题排查

## Q1：`ModuleNotFoundError: No module named 'agent_toolkit'`

原因：未以可编辑模式安装，或运行目录不对。

```bash
cd projects/agent-toolkit
pip install -e ".[dev]"
python -m pytest -q
```

`pyproject.toml` 已配置 `pythonpath = ["src"]`，在 pytest 中也可直接导入；独立脚本建议用 `pip install -e .` 或设置 `PYTHONPATH=src`。

## Q2：`pydantic_core` 相关 import 错误

原因：pydantic 版本过低。本项目使用 pydantic v2 API（`model_validate` / `model_fields`）。

```bash
pip install "pydantic>=2.5" "pydantic-settings>=2.1"
```

## Q3：为什么测试里没有真实 LLM 调用？

`RuleBasedLLM` 是本地确定性实现，关键词 + 正则驱动，完全离线。这是刻意设计：保证 CI 与离线环境可复现。接入真实模型只需实现 `llm/base.py:LLMProvider`，并在 `create_agent(llm=...)` 注入。

## Q4：Agent 报 `BUDGET_EXCEEDED` 怎么办？

看 `AgentResult.error` 与 `agent.trace.summary()`：

- `达到最大步数` → 调大 `AGENT_TOOLKIT_MAX_STEPS`；
- `工具调用次数达到上限` → 调大 `AGENT_TOOLKIT_MAX_TOOL_CALLS`；
- `检测到重复工具调用` → LLM 未收敛，检查是否提供了足够工具或目标是否可实现；
- `总耗时超过上限` → 调大 `AGENT_TOOLKIT_TIMEOUT_SECONDS`。

## Q5：工具失败后为什么没有抛异常而是返回了结果？

这是**失败降级**设计：`ToolExecutor` 把失败转成 `ToolResult(degraded=True, error=...)`，让 Agent 能继续并把错误反馈给 LLM。Trace 中的 `tool_degraded` 事件可用于告警。

## Q6：`long_memory` 注入后为什么是空的？

`LongTermMemory` 实现了 `__len__`，空实例在 Python 中为 falsy。本项目在 `ReActAgent.__init__` 中使用 `is not None` 判断，已修复该陷阱；若自行组装，请勿使用 `memory or DefaultMemory()` 写法。

## Q7：Windows 上路径/编码问题

所有文件读写均显式指定 `encoding="utf-8"`。SVG 示意文件可直接用浏览器打开。终端若出现中文乱码，可先执行 `chcp 65001`。
