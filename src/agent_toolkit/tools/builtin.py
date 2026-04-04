"""内置演示工具：计算器、天气 mock、知识检索 mock、SQL 查询 mock。

这些工具均为本地确定性实现，无外部网络依赖，便于离线演示与测试。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..errors import ToolExecutionError
from .base import BaseTool
from .registry import ToolRegistry


class CalculatorArgs(BaseModel):
    a: float = Field(description="左操作数")
    b: float = Field(description="右操作数")
    op: Literal["add", "sub", "mul", "div"] = Field(default="add", description="运算：add/sub/mul/div")


class CalculatorTool(BaseTool):
    """四则运算计算器，演示参数枚举校验与不可重试的语义错误。"""

    name = "calculator"
    description = "执行两数四则运算；op 取 add/sub/mul/div。"
    args_model = CalculatorArgs

    def _run(self, args: BaseModel) -> dict:
        assert isinstance(args, CalculatorArgs)
        operations = {
            "add": lambda: args.a + args.b,
            "sub": lambda: args.a - args.b,
            "mul": lambda: args.a * args.b,
            "div": lambda: args.a / args.b,
        }
        if args.op == "div" and args.b == 0:
            raise ToolExecutionError(self.name, "除数不能为 0", retriable=False)
        return {"expression": f"{args.a} {args.op} {args.b}", "result": operations[args.op]()}


class WeatherArgs(BaseModel):
    city: str = Field(min_length=1, description="城市名，如 北京")


class WeatherTool(BaseTool):
    """天气查询 mock：内置固定城市表，未知城市返回兜底数据。"""

    name = "weather"
    description = "查询指定城市当前天气（mock 数据）。"
    args_model = WeatherArgs

    _DATA = {
        "北京": {"temperature_c": 22, "condition": "晴", "humidity": 35},
        "上海": {"temperature_c": 26, "condition": "多云", "humidity": 60},
        "广州": {"temperature_c": 30, "condition": "雷阵雨", "humidity": 78},
        "深圳": {"temperature_c": 29, "condition": "小雨", "humidity": 82},
    }

    def _run(self, args: BaseModel) -> dict:
        assert isinstance(args, WeatherArgs)
        data = self._DATA.get(args.city, {"temperature_c": 20, "condition": "未知", "humidity": 50})
        return {"city": args.city, **data, "source": "mock"}


class KnowledgeSearchArgs(BaseModel):
    query: str = Field(min_length=1, description="检索关键词")
    top_k: int = Field(default=3, ge=1, le=10, description="返回条数 1-10")


class KnowledgeSearchTool(BaseTool):
    """知识检索 mock：基于关键词命中的简易打分，演示 RAG 检索入口。"""

    name = "knowledge_search"
    description = "从内置文档库检索相关片段（mock RAG），返回标题与命中分数。"
    args_model = KnowledgeSearchArgs

    _CORPUS = [
        {"doc_id": "D1", "title": "RAG  fundamentals", "content": "检索增强生成先召回再生成，降低幻觉。"},
        {"doc_id": "D2", "title": "ReAct 循环", "content": "ReAct 将推理与工具调用交替进行。"},
        {"doc_id": "D3", "title": "LoRA 微调", "content": "LoRA 通过低秩矩阵实现参数高效微调。"},
        {"doc_id": "D4", "title": "Function Calling", "content": "函数调用需要严格参数校验与 schema 描述。"},
    ]

    def _run(self, args: BaseModel) -> dict:
        assert isinstance(args, KnowledgeSearchArgs)
        scored = []
        for doc in self._CORPUS:
            text = f"{doc['title']} {doc['content']}".lower()
            hits = sum(text.count(token.lower()) for token in args.query.split() if token)
            if hits:
                scored.append({**doc, "score": float(hits)})
        scored.sort(key=lambda item: item["score"], reverse=True)
        return {"query": args.query, "results": scored[: args.top_k], "source": "mock"}


class SQLQueryArgs(BaseModel):
    sql: str = Field(min_length=1, description="SQL 查询语句")
    allow_write: bool = Field(default=False, description="是否允许写操作（演示安全开关）")


class SQLQueryTool(BaseTool):
    """SQL 查询 mock：仅允许 SELECT，演示 Text-to-SQL 的执行安全边界。"""

    name = "sql_query"
    description = "对内置示例表执行 SELECT 查询（mock）；默认拒绝写操作。"
    args_model = SQLQueryArgs

    _FORBIDDEN = ("drop ", "delete ", "update ", "insert ", "alter ", "truncate ")
    _MOCK_ROWS = [
        {"id": 1, "region": "华东", "amount": 1200},
        {"id": 2, "region": "华南", "amount": 980},
        {"id": 3, "region": "华北", "amount": 1500},
    ]

    def _run(self, args: BaseModel) -> dict:
        assert isinstance(args, SQLQueryArgs)
        normalized = args.sql.strip().lower()
        if any(keyword in normalized for keyword in self._FORBIDDEN) and not args.allow_write:
            raise ToolExecutionError(self.name, "检测到写操作，安全策略拒绝执行", retriable=False)
        if not normalized.startswith("select") and not args.allow_write:
            raise ToolExecutionError(self.name, "仅允许 SELECT 查询", retriable=False)
        return {
            "sql": args.sql,
            "columns": ["id", "region", "amount"],
            "rows": self._MOCK_ROWS,
            "row_count": len(self._MOCK_ROWS),
            "source": "mock",
        }


def register_default_tools(registry: ToolRegistry) -> ToolRegistry:
    """向注册表批量注册四个演示工具。"""
    for tool in (
        CalculatorTool(),
        WeatherTool(),
        KnowledgeSearchTool(),
        SQLQueryTool(),
    ):
        registry.register(tool)
    return registry
