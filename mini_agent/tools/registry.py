from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from mini_agent.types import SessionState

from .base import BaseTool, ToolResult
from .calculator import CalculatorTool
from .mock_search import MockSearchTool
from .todo import TodoTool
from .weather import WeatherTool


class ToolRegistry:
    """Registry that stores tools and calls them by name."""

    def __init__(self, tools: Iterable[BaseTool] | None = None) -> None:
        self._tools: dict[str, BaseTool] = {}
        for tool in tools or ():
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        if not isinstance(tool, BaseTool):
            raise TypeError("tool must inherit from BaseTool")
        if tool.name in self._tools:
            raise ValueError(f"tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise KeyError(f"unknown tool: {name}") from exc

    def call(
        self,
        name: str,
        arguments: dict[str, Any] | None,
        session: SessionState,
    ) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(
                name=name,
                ok=False,
                content=f"Unknown tool: {name}.",
                error="unknown_tool",
            )
        return tool.run(arguments, session)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def specs(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.spec.name,
                "description": tool.spec.description,
                "parameters": tool.spec.parameters,
            }
            for tool in self._tools.values()
        ]

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._tools


def build_tool_registry() -> ToolRegistry:
    """Create the default tool registry required by the project."""
    return ToolRegistry(
        [
            CalculatorTool(),
            MockSearchTool(),
            TodoTool(),
            WeatherTool(),
        ]
    )

