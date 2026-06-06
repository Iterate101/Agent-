from __future__ import annotations

from .base import BaseTool, ToolResult, ToolSpec, ToolValidationError
from .calculator import CalculatorTool
from .mock_search import MockSearchTool
from .registry import ToolRegistry, build_tool_registry
from .todo import TodoTool
from .weather import WeatherTool


REQUIRED_TOOL_NAMES: tuple[str, ...] = (
    "calculator",
    "mock_search",
    "todo",
    "weather",
)

__all__ = [
    "BaseTool",
    "CalculatorTool",
    "MockSearchTool",
    "REQUIRED_TOOL_NAMES",
    "TodoTool",
    "ToolRegistry",
    "ToolResult",
    "ToolSpec",
    "ToolValidationError",
    "WeatherTool",
    "build_tool_registry",
]

