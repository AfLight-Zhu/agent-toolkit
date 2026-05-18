# 架构说明

## 1. 分层设计

```
api/       高层入口：create_agent / quick_run，负责组装组件
  ↓
core/      编排层：ReActAgent 循环、TaskPlanner、ToolExecutor、Trace
  ↓
llm/       决策层：LLMProvider 接口 + RuleBasedLLM（离线 mock）
  ↓
tools/     能力层：BaseTool / ToolRegistry / 四个演示工具
  ↓
memory/    状态层：ShortTermMemory（滑窗） + LongTermMemory（结构化/持久化）
```

依赖方向单向向下；`config.py` / `errors.py` / `models.py` 为横切基础模块。

```mermaid
flowchart LR
    subgraph API["api 层"]
        A1["create_agent / quick_run"]
    end
    subgraph CORE["core 编排层"]
        C1["ReActAgent"]
        C2["TaskPlanner"]
        C3["ToolExecutor"]
        C4["Trace"]
    end
    subgraph DECIDE["决策与能力层"]
        L1["LLMProvider / RuleBasedLLM"]
        T1["ToolRegistry"]
        T2["BaseTool + 演示工具"]
    end
    subgraph STATE["状态层"]
        M1["ShortTermMemory"]
        M2["LongTermMemory"]
    end
    A1 --> C1
    C1 --> C2
    C1 --> L1
    C1 --> C3
    C1 --> M1
    C1 --> M2
    C3 --> T1
    T1 --> T2
    C1 --> C4
    C3 --> C4
```

## 2. 数据流（一次 run）

```mermaid
sequenceDiagram
    participant U as 用户
    participant AG as ReActAgent
    participant PL as TaskPlanner
    participant LLM as LLMProvider
    participant RG as ToolRegistry
    participant EX as ToolExecutor
    participant TR as Trace

    U->>AG: run(goal)
    AG->>TR: agent_start / plan_created
    AG->>PL: plan(goal, tool_names)
    loop 每步（受预算约束）
        AG->>AG: _check_budget(超时/调用数)
        AG->>LLM: generate(goal, history, schemas)
        alt LLM 给出 final_answer
            LLM-->>AG: final_answer
            AG->>TR: agent_finish
        else LLM 请求工具
            LLM-->>AG: ToolCall(name, arguments)
            AG->>RG: validate_call(call)
            RG-->>AG: 参数模型（失败反馈给 LLM）
            AG->>EX: execute(call)
            EX->>RG: execute(call)
            RG-->>EX: 工具输出 / 异常
            EX->>TR: tool_success / tool_error / tool_degraded
            EX-->>AG: ToolResult
            AG->>AG: 写入短期记忆 + 沉淀长期记忆
        end
    end
    AG-->>U: AgentResult(answer, steps, error, latency)
```

## 3. 关键设计决策

### 3.1 Function Calling 的参数选择 & 校验

- `BaseTool.args_model`（pydantic `BaseModel`）是参数的唯一真相来源。
- `schema()` 反射字段生成 OpenAI 兼容的 `{"type":"function", ...}` schema，枚举自动写入 `enum`，必填项写入 `required`。
- `validate()` 在**执行前**用 `model_validate` 校验；失败抛 `ToolValidationError`，Agent 把错误作为 observation 反馈给 LLM 让其修正，而不是让进程崩溃。
- 被禁止的语义操作（除零、DROP TABLE）使用 `ToolExecutionError(retriable=False)`，避免无意义重试。

### 3.2 Agent 循环的终止保障

四层预算守卫见 `core/agent.py:_check_budget` 与 `core/agent.py:_signature`：

1. `max_steps`：循环步数上限；
2. `max_tool_calls`：工具调用数上限（含校验失败调用）；
3. `timeout_seconds`：基于 `time.monotonic()` 的全局超时；
4. 重复调用签名：工具名 + 排序后的参数 JSON，连续出现超过 2 次即抛 `BudgetExceededError`。

任何触发都以结构化 `AgentResult(success=False, error=...)` 返回，并写入 Trace 的 `budget_exceeded` / `loop_detected` 事件。

### 3.3 失败降级与重试

`core/executor.py` 的策略：

- 超时：`ThreadPoolExecutor` + `Future.result(timeout)`，超时后 `shutdown(wait=False)` 不阻塞主流程；
- 重试：仅 `ToolExecutionError.retriable=True` 才重试，退避 `backoff * 2^(attempt-1)`；
- 降级：所有失败统一转成 `ToolResult(success=False, degraded=True, error=...)`，Agent 循环继续，Trace 留痕。

### 3.4 记忆从短期扩展到长期

- 短期：`ShortTermMemory` 固定容量滑窗，存放 user/tool/assistant 消息，直接喂给 LLM；
- 长期：`LongTermMemory` 以 key 索引，含 `category` / `tags` / `hit_count`，支持关键词检索和 JSON 持久化；
- 沉淀：每次工具成功执行后，`_promote_to_long_term` 把结果写为 `category="tool_result"` 的结构化记录，可跨会话复用。

### 3.5 可插拔 LLM

`LLMProvider.generate(goal, history, tool_schemas)` 是唯一抽象边界。默认 `RuleBasedLLM` 用关键词和正则实现确定性决策，无需网络即可跑通演示；接入真实模型只需实现该接口，Agent / 工具 / 记忆层无需改动。

## 4. 误差与边界

- `ToolExecutor` 兜底捕获所有未预期异常，避免单个工具击垮整个循环；
- 空记忆实例因 `__len__ == 0` 会被 Python 判为 falsy，构造时用 `is not None` 显式判断，避免注入的空记忆被默认实例替换；
- 所有演示工具的数值均为 **mock 数据**，不代表真实天气/数据库。
