from __future__ import annotations

import ast
import operator
from typing import Any

from mini_agent.types import SessionState

from .base import BaseTool, ToolResult, ToolSpec, ToolValidationError, required_string


class CalculatorTool(BaseTool):
    """Safely evaluates simple arithmetic expressions."""

    spec = ToolSpec(
        name="calculator",
        description="Safely calculate a simple arithmetic expression.",
        parameters={
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Arithmetic expression using numbers and + - * / // % ** parentheses.",
                }
            },
            "required": ["expression"],
        },
    )

    _binary_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    _unary_ops = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }
    _max_expression_length = 200
    _max_abs_value = 1_000_000_000
    _max_power_exponent = 10

    def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
        expression = required_string(arguments, "expression")
        if len(expression) > self._max_expression_length:
            raise ToolValidationError("expression is too long")

        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise ToolValidationError("expression must be valid arithmetic") from exc

        return {"expression": expression, "tree": tree}

    def _run(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        del session
        value = self._eval(arguments["tree"])
        normalized = int(value) if isinstance(value, float) and value.is_integer() else value
        return self.success(
            content=str(normalized),
            data={
                "expression": arguments["expression"],
                "value": normalized,
            },
        )

    def _eval(self, node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return self._eval(node.body)

        if isinstance(node, ast.Constant):
            return self._eval_constant(node.value)

        if isinstance(node, ast.UnaryOp):
            op = self._unary_ops.get(type(node.op))
            if op is None:
                raise ToolValidationError("unsupported unary operator")
            return self._guard_number(op(self._eval(node.operand)))

        if isinstance(node, ast.BinOp):
            op = self._binary_ops.get(type(node.op))
            if op is None:
                raise ToolValidationError("unsupported binary operator")
            left = self._eval(node.left)
            right = self._eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > self._max_power_exponent:
                raise ToolValidationError("power exponent is too large")
            return self._guard_number(op(left, right))

        raise ToolValidationError("only simple arithmetic expressions are allowed")

    def _eval_constant(self, value: Any) -> int | float:
        if type(value) not in (int, float):
            raise ToolValidationError("only numeric literals are allowed")
        return self._guard_number(value)

    def _guard_number(self, value: int | float) -> int | float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ToolValidationError("result must be numeric")
        if abs(value) > self._max_abs_value:
            raise ToolValidationError("result is too large")
        return value

