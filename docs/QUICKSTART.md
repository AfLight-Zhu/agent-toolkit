# 快速开始

## 1. 环境

- Python 3.10+（已在 3.13 验证）
- 无需 GPU、无需网络、无需真实 API Key

## 2. 安装

```bash
cd projects/agent-toolkit
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## 3. 配置（可选）

```bash
cp .env.example .env
```

默认使用本地 `mock` LLM，不改配置即可运行。若要调整预算，编辑 `.env`：

```env
AGENT_TOOLKIT_MAX_STEPS=10
AGENT_TOOLKIT_TIMEOUT_SECONDS=30.0
```

## 4. 运行演示

```bash
# 示例 1：单工具 Function Calling
python examples/basic_agent.py

# 示例 2：多工具编排 + 长期记忆持久化 + Trace
python examples/multi_tool_demo.py

# 批量脚本：5 个目标 + Trace JSON 导出
python scripts/run_demo.py
```

也可以直接用一行代码：

```bash
python -c "from agent_toolkit import quick_run; print(quick_run('计算 12 乘以 5').answer)"
```

## 5. 运行测试

```bash
python -m pytest -q
```

预期输出（离线，无需网络）：

```
..............................................  [100%]
46 passed in 0.76s
```

## 6. 代码检查

```bash
python -m ruff check src tests
```

预期：`All checks passed!`

## 7. 常见问题

见 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)。
