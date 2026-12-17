# 变更记录

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## 0.4.0 (2026-12-17)

- 新增 `OpenAICompatibleLLM`：基于 OpenAI 兼容 `/chat/completions` 的真实 Function Calling 实现（仅标准库，可接 DeepSeek / OpenAI）。
- 新增 `build_llm(settings)` 工厂：`llm_provider=openai_compatible` 时校验密钥并装配真实模型，`create_agent()` 自动按配置选择。
- 配置新增 `llm_model`、`llm_base_url`、`llm_api_key`、`llm_temperature`、`llm_timeout_seconds`（密钥仅从环境变量/.env 读取）。
- 历史消息序列化为兼容任意网关的文本观察；严格解析 tool_calls 参数 JSON，异常映射为 `LLMError`。
- 新增 7 个离线测试（mock HTTP），共 53 passed。

## 0.3.0 (2026-05-18)

- 新增长期结构化记忆（key 索引、标签检索、JSON 持久化）及短期→长期沉淀示例。
- 新增执行 Trace 可观测结构，记录规划、LLM 决策、工具成功/失败/降级事件。

## 0.2.0 (2026-04-12)

- 新增工具执行器：超时控制、指数退避重试、失败降级为结构化结果。
- 新增 Agent 循环预算守卫：最大步数、工具调用上限、全局超时、重复调用检测。
- 新增任务规划器与可插拔 LLM 接口（本地规则 mock 实现）。

## 0.1.0 (2026-03-14)

- 初始化项目骨架、配置（环境变量 + pydantic 校验）与类型化异常体系。
- 实现工具注册表、Function Calling schema 导出与四个演示工具。
