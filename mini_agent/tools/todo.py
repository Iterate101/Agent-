from __future__ import annotations

import re
from typing import Any

from mini_agent.types import SessionState

from .base import (
    BaseTool,
    ToolResult,
    ToolSpec,
    ToolValidationError,
    optional_string,
    required_string,
)


TODO_STATUSES = {"pending", "in_progress", "done", "canceled"}
TODO_ACTIONS = {"create", "list", "update", "get"}


class TodoTool(BaseTool):
    """Manages durable todo state in the current session."""

    spec = ToolSpec(
        name="todo",
        description="Create, list, update, or get todos stored in session state.",
        parameters={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": sorted(TODO_ACTIONS)},
                "id": {"type": "string"},
                "title": {"type": "string"},
                "details": {"type": "string"},
                "status": {"type": "string", "enum": sorted(TODO_STATUSES)},
            },
            "required": ["action"],
        },
    )

    def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
        action = required_string(arguments, "action")
        if action not in TODO_ACTIONS:
            raise ToolValidationError(
                f"action must be one of {', '.join(sorted(TODO_ACTIONS))}"
            )

        if action == "create":
            status = optional_string(arguments, "status", "pending") or "pending"
            self._validate_status(status)
            return {
                "action": action,
                "title": required_string(arguments, "title"),
                "details": optional_string(arguments, "details", "") or "",
                "status": status,
            }

        if action == "list":
            status = optional_string(arguments, "status")
            if status is not None and status:
                self._validate_status(status)
            return {
                "action": action,
                "status": status or None,
            }

        todo_id = required_string(arguments, "id")
        if action == "get":
            return {
                "action": action,
                "id": todo_id,
            }

        title = optional_string(arguments, "title")
        details = optional_string(arguments, "details")
        status = optional_string(arguments, "status")
        if status is not None and status:
            self._validate_status(status)
        if title is None and details is None and status is None:
            raise ToolValidationError(
                "update requires at least one of title, details, or status"
            )
        return {
            "action": action,
            "id": todo_id,
            "title": title,
            "details": details,
            "status": status,
        }

    def _run(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        action = arguments["action"]
        if action == "create":
            return self._create(arguments, session)
        if action == "list":
            return self._list(arguments, session)
        if action == "get":
            return self._get(arguments, session)
        if action == "update":
            return self._update(arguments, session)
        raise ToolValidationError("unsupported todo action")

    def _create(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        todo = {
            "id": self._next_id(session),
            "title": arguments["title"],
            "details": arguments["details"],
            "status": arguments["status"],
        }
        session.todos.append(todo)
        return self.success(
            content=f"Created todo {todo['id']}.",
            data={"todo": dict(todo)},
        )

    def _list(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        status = arguments["status"]
        todos = [
            dict(todo)
            for todo in session.todos
            if status is None or todo.get("status") == status
        ]
        return self.success(
            content=f"Found {len(todos)} todo(s).",
            data={
                "todos": todos,
                "status": status,
            },
        )

    def _get(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        todo = self._find(session, arguments["id"])
        if todo is None:
            return self.failure(
                f"Todo {arguments['id']} was not found.",
                error="not_found",
                data={"id": arguments["id"]},
            )
        return self.success(
            content=f"Found todo {todo['id']}.",
            data={"todo": dict(todo)},
        )

    def _update(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        todo = self._find(session, arguments["id"])
        if todo is None:
            return self.failure(
                f"Todo {arguments['id']} was not found.",
                error="not_found",
                data={"id": arguments["id"]},
            )

        for key in ("title", "details", "status"):
            value = arguments.get(key)
            if value is not None:
                todo[key] = value

        return self.success(
            content=f"Updated todo {todo['id']}.",
            data={"todo": dict(todo)},
        )

    def _validate_status(self, status: str) -> None:
        if status not in TODO_STATUSES:
            raise ToolValidationError(
                f"status must be one of {', '.join(sorted(TODO_STATUSES))}"
            )

    def _find(
        self,
        session: SessionState,
        todo_id: str,
    ) -> dict[str, Any] | None:
        return next(
            (todo for todo in session.todos if todo.get("id") == todo_id),
            None,
        )

    def _next_id(self, session: SessionState) -> str:
        numbers = []
        for todo in session.todos:
            match = re.fullmatch(r"todo-(\d+)", str(todo.get("id", "")))
            if match:
                numbers.append(int(match.group(1)))
        return f"todo-{max(numbers, default=0) + 1}"

