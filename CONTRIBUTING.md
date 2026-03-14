# 贡献指南

欢迎提交 Issue 与 PR。

## 开发环境

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## 约定

- 新增工具需继承 `BaseTool`，提供 pydantic 参数模型与中文 docstring，并在 `tests/` 补充用例。
- 所有外部依赖（LLM、网络、数据库）必须在测试中 mock，保证 `python -m pytest -q` 离线通过。
- 提交信息使用语义化前缀：`chore:` / `feat:` / `fix:` / `test:` / `docs:` / `ci:`。
- 禁止提交真实密钥，`.env.example` 仅保留占位值。
