from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from mini_agent.types import SessionState


@dataclass
class ToolSpec:
    """Static tool metadata exposed to the agent runtime."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class ToolResult:
    """Structured result returned by every tool."""

    name: str
    ok: bool
    content: str
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class ToolValidationError(ValueError):
    """Raised when tool arguments fail validation."""


class BaseTool(ABC):
    """Base class with validation and exception-to-result handling."""

    spec: ToolSpec

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def description(self) -> str:
        return self.spec.description

    @property
    def parameters(self) -> dict[str, Any]:
        return self.spec.parameters

    def run(
        self,
        arguments: Mapping[str, Any] | None,
        session: SessionState,
    ) -> ToolResult:
        """Validate arguments, execute the tool, and catch failures."""
        try:
            if not isinstance(arguments, Mapping):
                raise ToolValidationError("arguments must be an object")

            validated = self.validate_args(dict(arguments))
            return self._run(validated, session)
        except ToolValidationError as exc:
            return self.failure(str(exc), error="validation_error")
        except Exception as exc:
            return self.failure(
                "Tool execution failed.",
                error=f"{type(exc).__name__}: {exc}",
            )

    def success(
        self,
        content: str,
        data: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(
            name=self.name,
            ok=True,
            content=content,
            data=data or {},
        )

    def failure(
        self,
        content: str,
        error: str,
        data: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(
            name=self.name,
            ok=False,
            content=content,
            data=data or {},
            error=error,
        )

    @abstractmethod
    def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Return normalized arguments or raise ToolValidationError."""

    @abstractmethod
    def _run(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        """Execute the tool after validation."""


def required_string(arguments: dict[str, Any], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolValidationError(f"{key} must be a non-empty string")
    return value.strip()


def optional_string(
    arguments: dict[str, Any],
    key: str,
    default: str | None = None,
) -> str | None:
    value = arguments.get(key, default)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolValidationError(f"{key} must be a string")
    return value.strip()


def optional_int(
    arguments: dict[str, Any],
    key: str,
    default: int,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    value = arguments.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolValidationError(f"{key} must be an integer")
    if minimum is not None and value < minimum:
        raise ToolValidationError(f"{key} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ToolValidationError(f"{key} must be at most {maximum}")
    return value

