# agent-toolkit

> 轻量多工具 Agent 编排框架 —— 把 Function Calling、ReAct 循环、记忆、规划与可观测执行收敛进一个离线可跑的工程骨架。

[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![build](https://img.shields.io/badge/CI-pytest%20passing-brightgreen.svg)
![demo](https://img.shields.io/badge/demo-offline-2ea44f.svg)

一个面向 RAG / Agent 落地场景的轻量编排框架：工具注册与调度、Function Calling 参数校验、ReAct 推理循环、短期/长期记忆、任务规划、执行 Trace、失败重试与预算控制。默认使用本地规则版 LLM，完全离线即可演示与测试。

- 🧩 **工具即插即用**：pydantic 参数模型自动生成 Function Calling schema，注册即用。
- 🔁 **可控 Agent 循环**：最大步数 / 调用数 / 全局超时 / 重复调用检测四层守卫。
- 🛡️ **失败可降级**：超时控制、指数退避重试、结构化降级结果，单个工具不会拖垮循环。
- 🧠 **记忆分层**：短期消息滑窗 + 长期结构化记忆（标签检索、JSON 持久化）。
- 🔍 **全程可观测**：Trace 记录规划、决策、工具成败与预算事件。

## 📷 截图预览

![Agent 执行轨迹示意图](assets/screenshots/agent-trace.svg)

*图 1：Agent 执行轨迹与预算守卫 —— 示意图（Schematic），非真实截图。*

![终端输出示意图](assets/screenshots/terminal-output.svg)

*图 2：演示脚本与测试终端输出 —— 示意图（Schematic），非真实截图。*

## 🚀 快速开始

```bash
cd agent-toolkit
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -e ".[dev]"

# 单工具演示
python examples/basic_agent.py

# 多工具 + 记忆 + Trace 演示
python examples/multi_tool_demo.py

# 离线测试
python -m pytest -q

# 可选：切换真实 Function Calling（DeepSeek，OpenAI 兼容网关）
export AGENT_TOOLKIT_LLM_PROVIDER=openai_compatible \
  AGENT_TOOLKIT_LLM_BASE_URL=https://api.deepseek.com AGENT_TOOLKIT_LLM_MODEL=deepseek-chat \
  AGENT_TOOLKIT_LLM_API_KEY=sk-你的密钥
python examples/basic_agent.py        # DeepSeek 决策调用工具 -> 工具执行 -> 汇总回答
```

默认无需 API Key、无需网络。配置从环境变量读取，见 `.env.example` 与 [QUICKSTART.md](docs/QUICKSTART.md)。

## 🏗️ 架构

```mermaid
flowchart LR
    U["用户目标"] --> API["api: create_agent / quick_run"]
    API --> AG["core: ReActAgent 循环"]
    AG --> PL["core: TaskPlanner 规划"]
    AG --> LLM["llm: LLMProvider / RuleBasedLLM"]
    AG --> EX["core: ToolExecutor"]
    EX --> RG["tools: ToolRegistry"]
    RG --> TOOLS["tools: 计算器 / 天气 / 知识检索 / SQL"]
    AG --> STM["memory: 短期滑窗"]
    AG --> LTM["memory: 长期结构化记忆"]
    AG --> TR["core: Trace 可观测"]

    classDef user fill:#3b82f6,color:#fff;
    classDef data fill:#22c55e,color:#fff;
    classDef model fill:#a855f7,color:#fff;
    classDef out fill:#f97316,color:#fff;
    class U user;
    class RG,TOOLS data;
    class LLM,PL model;
    class TR out;
```

分层说明、数据流时序图与关键决策见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## ✨ 核心特性

| 特性 | 做了什么 | 解决什么问题 |
| --- | --- | --- |
| 工具注册与 schema 导出 | `ToolRegistry` + pydantic 反射生成 OpenAI 兼容函数描述 | 工具定义与 LLM 提示不同步、手写 schema 易错 |
| Function Calling 参数校验 | 执行前 `model_validate`，错误回灌给 LLM | 模型幻觉参数导致运行时崩溃 |
| 四层预算守卫 | 步数 / 调用数 / 超时 / 重复签名 | Agent 死循环与无限计费调用 |
| 失败降级与重试 | 线程池超时 + 指数退避 + `degraded` 结果 | 单点工具故障击穿整个任务 |
| 记忆分层 | 短期滑窗 + 长期 key/tags/持久化 | 上下文窗口有限、跨会话知识无法复用 |
| Trace 可观测 | 结构化事件流 + JSON 导出 | 黑盒 Agent 难以复盘与评测 |

## 🎯 难点与解法

### 难点 1：Function Calling 的工具选择与参数校验

- **朴素做法**：把工具说明写进 prompt，拿到 JSON 后直接 `**kwargs` 调用。
- **为何不行**：LLM 会编造参数名/类型，枚举外取值、缺失必填项、注入式 SQL 都会导致运行期异常；手写 schema 还会和代码漂移。
- **本方案**：每个工具用 pydantic `args_model` 作为唯一真相来源，`schema()` 自动反射出 JSON Schema（含 `required` / `enum`）；执行前统一校验，失败抛 `ToolValidationError`，Agent 把错误文本写回工具 observation，让 LLM 有机会修正；语义级禁止（除零、DROP TABLE）用 `retriable=False` 直接拒绝。见 `src/agent_toolkit/tools/base.py` 与 `core/agent.py`。

### 难点 2：Agent 循环如何防止死循环 / 无限调用

- **朴素做法**：`while True` 直到 LLM 说完成。
- **为何不行**：模型可能反复调用同一工具，或对无法完成的目标无限尝试，造成时间与 token 失控。
- **本方案**：四层守卫——`max_steps`、`max_tool_calls`、`time.monotonic()` 全局超时、工具名+规范化参数的重复签名（超过 2 次即终止）。触发后返回 `AgentResult(success=False, error=...)`，并写入 Trace 的 `loop_detected` / `budget_exceeded`。见 `core/agent.py:_check_budget` / `_signature`。

### 难点 3：工具失败如何降级与重试

- **朴素做法**：异常直接向上抛，任务终止。
- **为何不行**：一个天气接口抖动就让整个 Agent 失败，且瞬时故障本可重试。
- **本方案**：`ToolExecutor` 用 `ThreadPoolExecutor` + `Future.result(timeout)` 施加强超时；只有 `retriable=True` 的错误按 `backoff * 2^n` 退避重试；所有失败统一降级为 `ToolResult(degraded=True, error=...)`，Agent 继续运行并留痕。见 `core/executor.py`。

### 难点 4：记忆从短期对话扩展到长期结构化记忆

- **朴素做法**：把历史消息全部塞回上下文。
- **为何不行**：窗口有限、成本线性增长、跨会话知识丢失。
- **本方案**：`ShortTermMemory` 固定容量滑窗服务当前决策；`LongTermMemory` 以 key 索引，带 `category` / `tags` / `hit_count` 与关键词检索、JSON 持久化；每次工具成功后由 `_promote_to_long_term` 自动沉淀为可复用记录。见 `memory/` 与 `tests/test_memory.py`。

## 🧪 测试

```bash
python -m pytest -q
```

**实测结果（Python 3.13.14，离线）：**

```
..............................................  [100%]
53 passed in 0.62s（含 OpenAI 兼容 Function Calling 的 mock 测试）
```

覆盖场景：配置校验与环境变量覆盖、类型化异常、Function Calling schema 导出、四个内置工具的正确性与安全边界、注册表重复/缺失、短期滑窗、长期记忆检索与持久化往返、重试/超时/降级、Agent 单工具与多工具收敛、预算守卫、死循环检测、Trace 事件与 API 入口。所有外部调用均为本地 mock，无网络依赖。

## 📁 目录结构

```
agent-toolkit/
├── .github/workflows/ci.yml       # lint + 多版本 pytest
├── src/agent_toolkit/
│   ├── __init__.py                 # 高层 API 导出
│   ├── config.py                   # 环境变量配置 + 快速失败
│   ├── errors.py                   # 类型化异常体系
│   ├── models.py                   # ToolCall / ToolResult / AgentResult 等
│   ├── api/agent.py                # create_agent / quick_run
│   ├── core/
│   │   ├── agent.py                # ReAct 循环 + 四层预算守卫
│   │   ├── executor.py             # 超时 / 重试 / 降级
│   │   ├── planner.py              # 任务规划
│   │   └── trace.py                # 可观测事件流
│   ├── llm/{base,mock}.py          # 可插拔接口 + 本地规则实现
│   ├── memory/{short_term,long_term}.py
│   └── tools/{base,builtin,registry}.py
├── tests/                          # conftest + 8 个测试文件（46 用例）
├── docs/{ARCHITECTURE,QUICKSTART,TROUBLESHOOTING}.md
├── examples/{basic_agent,multi_tool_demo}.py
├── assets/screenshots/             # 2 张 SVG 示意图（Schematic）
├── scripts/run_demo.py             # 批量演示 + Trace 导出
├── .env.example / .gitignore / pyproject.toml / requirements.txt
├── LICENSE / CHANGELOG.md / CONTRIBUTING.md
└── README.md
```

## 📚 技术栈

| 组件 | 版本 | 用途 |
| --- | --- | --- |
| Python | 3.10+（实测 3.13.14） | 运行时 |
| pydantic | ≥2.5 | 参数/配置校验、schema 反射 |
| pydantic-settings | ≥2.1 | 环境变量配置加载 |
| pytest | ≥8.0 | 单元测试（离线） |
| ruff | ≥0.5 | lint（CI） |
| mypy | ≥1.9 | 可选类型检查 |

无任何重量级/冷门依赖；不依赖向量库、GPU 或真实模型服务。

## 🙏 参考与致谢

本项目的核心代码为独立编写，以下开源项目与资料在**设计思路**上提供了重要参考：

1. **LangChain Agents** — MIT License — https://github.com/langchain-ai/langchain
   - 借鉴：工具描述驱动 LLM 决策、Agent/Executor 的职责划分。
   - 改进：不引入庞大框架，用 pydantic 参数模型单一来源生成 schema，并把预算守卫显式化、可配置化。
2. **LangGraph** — MIT License — https://github.com/langchain-ai/langgraph
   - 借鉴：把 Agent 视作可观测的状态流转，而非黑盒调用。
   - 改进：用轻量 `Trace` 事件流替代完整图运行时，降低本地演示与测试成本。
3. **ReAct: Synergizing Reasoning and Acting in Language Models** — Yao et al., 2022（ICLR 2023）— https://arxiv.org/abs/2210.03629
   - 借鉴：推理与工具调用交替进行的循环范式。
   - 改进：增加重复调用检测与全局超时，避免论文式循环在工程中出现无限调用。
4. **AutoGPT** — MIT License — https://github.com/Significant-Gravitas/AutoGPT
   - 借鉴：任务分解与记忆分层的产品理念。
   - 改进：以本地确定性 mock LLM 实现全流程，使记忆与规划逻辑可离线单元测试。
5. **OpenAI Function Calling 文档** — https://platform.openai.com/docs/guides/function-calling
   - 借鉴：`tools` / `function` 的 JSON schema 字段约定（`name`、`description`、`parameters`、`required`）。
   - 改进：把参数校验前置到 pydantic，并将校验错误结构化回灌给模型，而非依赖模型自觉。

## 📄 许可证

MIT License © 2026 Zhu Guanghui. 详见 [LICENSE](LICENSE)。

## 👤 作者

**朱光辉** — 约 6 年开发经验（数据开发起家），近 2 年专注 AI 应用落地（RAG / Agent / 微调 / Text-to-SQL / 数据治理）。
