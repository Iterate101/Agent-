from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


MessageRole = Literal["system", "user", "assistant", "tool"]


@dataclass
class Message:
    """A conversation message stored in a session."""

    role: MessageRole
    content: str
    name: str | None = None


@dataclass
class ToolCall:
    """A parsed tool call selected by the agent."""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionState:
    """Durable state for a multi-turn agent session."""

    session_id: str
    messages: list[Message] = field(default_factory=list)
    todos: list[dict[str, Any]] = field(default_factory=list)
    traces: list[dict[str, Any]] = field(default_factory=list)
    memory: dict[str, Any] = field(default_factory=dict)
    pending_tool_calls: list[ToolCall] = field(default_factory=list)
    step_count: int = 0
    updated_at: str | None = None


@dataclass
class AgentConfig:
    """Runtime configuration for the mini agent."""

    session_dir: str = ".mini_agent_sessions"
    trace_dir: str = ".mini_agent_traces"
    model: str = "replace-with-supported-model"
    max_steps: int = 6


@dataclass
class AgentResponse:
    """Structured response returned by one runtime turn."""

    session_id: str
    answer: str
    traces: list[dict[str, Any]] = field(default_factory=list)
    max_steps_reached: bool = False
