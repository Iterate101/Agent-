from __future__ import annotations

from typing import Any

import pytest

from mini_agent.tools import (
    BaseTool,
    CalculatorTool,
    MockSearchTool,
    TodoTool,
    ToolRegistry,
    ToolResult,
    ToolSpec,
    WeatherTool,
    build_tool_registry,
)
from mini_agent.types import SessionState


def test_default_registry_registers_required_tools() -> None:
    registry = build_tool_registry()

    assert registry.names() == ["calculator", "mock_search", "todo", "weather"]
    assert "calculator" in registry
    assert registry.get("weather").name == "weather"


def test_registry_rejects_duplicate_tools() -> None:
    registry = ToolRegistry([CalculatorTool()])

    with pytest.raises(ValueError):
        registry.register(CalculatorTool())


def test_registry_returns_structured_error_for_unknown_tool() -> None:
    result = build_tool_registry().call(
        "missing",
        {},
        SessionState(session_id="s1"),
    )

    assert result == ToolResult(
        name="missing",
        ok=False,
        content="Unknown tool: missing.",
        error="unknown_tool",
    )


def test_base_tool_catches_unexpected_exceptions() -> None:
    class BrokenTool(BaseTool):
        spec = ToolSpec(
            name="broken",
            description="Raises during execution.",
            parameters={"type": "object"},
        )

        def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
            return arguments

        def _run(
            self,
            arguments: dict[str, Any],
            session: SessionState,
        ) -> ToolResult:
            raise RuntimeError("boom")

    result = BrokenTool().run({}, SessionState(session_id="s1"))

    assert result.ok is False
    assert result.name == "broken"
    assert result.error == "RuntimeError: boom"


def test_calculator_evaluates_simple_math_safely() -> None:
    result = CalculatorTool().run(
        {"expression": "(2 + 3) * 4 - 5 / 5"},
        SessionState(session_id="s1"),
    )

    assert result.ok is True
    assert result.content == "19"
    assert result.data["value"] == 19


def test_calculator_rejects_code_execution() -> None:
    result = CalculatorTool().run(
        {"expression": "__import__('os').system('echo unsafe')"},
        SessionState(session_id="s1"),
    )

    assert result.ok is False
    assert result.error == "validation_error"
    assert "only simple arithmetic" in result.content


def test_calculator_validates_arguments() -> None:
    result = CalculatorTool().run({}, SessionState(session_id="s1"))

    assert result.ok is False
    assert result.error == "validation_error"
    assert "expression" in result.content


def test_mock_search_returns_local_results() -> None:
    result = MockSearchTool().run(
        {"query": "agent runtime", "limit": 2},
        SessionState(session_id="s1"),
    )

    assert result.ok is True
    assert result.data["query"] == "agent runtime"
    assert result.data["results"][0]["url"].startswith("mock://")
    assert len(result.data["results"]) <= 2


def test_mock_search_validates_limit() -> None:
    result = MockSearchTool().run(
        {"query": "agent", "limit": 0},
        SessionState(session_id="s1"),
    )

    assert result.ok is False
    assert result.error == "validation_error"
    assert "at least 1" in result.content


def test_todo_create_list_get_and_update_share_session_state() -> None:
    session = SessionState(session_id="s1")
    tool = TodoTool()

    created = tool.run(
        {
            "action": "create",
            "title": "Check Beijing weather",
            "details": "Remind user to bring an umbrella if it rains.",
        },
        session,
    )
    listed = tool.run({"action": "list"}, session)
    updated = tool.run(
        {"action": "update", "id": "todo-1", "status": "in_progress"},
        session,
    )
    fetched = tool.run({"action": "get", "id": "todo-1"}, session)

    assert created.ok is True
    assert created.data["todo"]["id"] == "todo-1"
    assert listed.data["todos"][0]["title"] == "Check Beijing weather"
    assert updated.data["todo"]["status"] == "in_progress"
    assert fetched.data["todo"]["status"] == "in_progress"
    assert session.todos[0]["status"] == "in_progress"


def test_todo_validates_action_and_status() -> None:
    tool = TodoTool()
    session = SessionState(session_id="s1")

    bad_action = tool.run({"action": "delete"}, session)
    bad_status = tool.run(
        {"action": "create", "title": "Task", "status": "blocked"},
        session,
    )

    assert bad_action.ok is False
    assert bad_action.error == "validation_error"
    assert bad_status.ok is False
    assert "status" in bad_status.content


def test_todo_missing_id_returns_structured_not_found() -> None:
    result = TodoTool().run(
        {"action": "get", "id": "todo-404"},
        SessionState(session_id="s1"),
    )

    assert result.ok is False
    assert result.error == "not_found"
    assert result.data == {"id": "todo-404"}


def test_weather_returns_known_mock_weather() -> None:
    result = WeatherTool().run(
        {"location": "Beijing", "unit": "fahrenheit", "date": "tomorrow"},
        SessionState(session_id="s1"),
    )

    assert result.ok is True
    assert result.data["source"] == "mock"
    assert result.data["location"] == "Beijing"
    assert result.data["condition"] == "light rain"
    assert result.data["unit"] == "F"


def test_weather_validates_arguments() -> None:
    result = WeatherTool().run(
        {"location": "Beijing", "unit": "kelvin"},
        SessionState(session_id="s1"),
    )

    assert result.ok is False
    assert result.error == "validation_error"
    assert "unit" in result.content

