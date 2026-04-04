"""工具抽象基类：统一参数校验与执行入口，参数模型自动生成 Function Calling schema。"""

from __future__ import annotations

import types
from abc import ABC, abstractmethod
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, ValidationError

from ..errors import ToolValidationError
from ..models import ToolParameter, ToolSchema


class EmptyArgs(BaseModel):
    """无参数工具的空参数模型（避免直接实例化 pydantic BaseModel）。"""


def _json_type(annotation: Any) -> str:
    """把 Python 类型注解映射为 JSON Schema 基础类型。"""
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        non_none = [arg for arg in get_args(annotation) if arg is not type(None)]
        return _json_type(non_none[0]) if non_none else "string"
    mapping = {int: "integer", float: "number", bool: "boolean", str: "string", dict: "object", list: "array"}
    return mapping.get(annotation, "string")


class BaseTool(ABC):
    """所有工具的基类。

    子类只需定义 ``name`` / ``description`` / ``args_model`` 并实现 ``_run``，
    参数校验与 schema 导出由基类统一处理（Function Calling 难点之一）。
    """

    name: str = ""
    description: str = ""
    args_model: type[BaseModel] = EmptyArgs

    def schema(self) -> ToolSchema:
        """由 pydantic 参数模型反射生成工具 schema。"""
        params: list[ToolParameter] = []
        for field_name, field in self.args_model.model_fields.items():
            annotation = field.annotation
            enum_values: list[str] | None = None
            if annotation is not None:
                for arg in get_args(annotation):
                    if isinstance(arg, str):
                        enum_values = list(get_args(annotation))
                        break
            params.append(
                ToolParameter(
                    name=field_name,
                    type=_json_type(annotation),
                    description=field.description or "",
                    required=field.is_required(),
                    enum=enum_values,
                )
            )
        return ToolSchema(name=self.name, description=self.description, parameters=params)

    def validate(self, arguments: dict[str, Any]) -> BaseModel:
        """用 pydantic 校验并规范化参数；失败抛类型化异常。"""
        try:
            return self.args_model.model_validate(arguments)
        except ValidationError as exc:
            raise ToolValidationError(self.name, str(exc)) from exc

    def execute(self, arguments: dict[str, Any]) -> Any:
        """校验后执行工具逻辑。"""
        validated = self.validate(arguments)
        return self._run(validated)

    @abstractmethod
    def _run(self, args: BaseModel) -> Any:
        """工具真实逻辑，由子类实现。"""
