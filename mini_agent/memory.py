from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .types import Message, MessageRole, SessionState, ToolCall


DEFAULT_SESSION_DIR = ".mini_agent_sessions"


def load_session(
    session_id: str,
    base_dir: str | Path | None = None,
) -> SessionState:
    """Load an existing session or return an empty session state."""
    path = _session_path(session_id, base_dir)
    if not path.exists():
        return _touch(SessionState(session_id=session_id))

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"session file is not valid JSON: {path}") from exc

    stored_session_id = payload.get("session_id", session_id)
    if stored_session_id != session_id:
        raise ValueError(
            f"session id mismatch: expected {session_id}, got {stored_session_id}"
        )

    return SessionState(
        session_id=session_id,
        messages=[
            Message(
                role=_message_role(item.get("role")),
                content=str(item.get("content", "")),
                name=item.get("name"),
            )
            for item in payload.get("messages", [])
            if isinstance(item, dict)
        ],
        todos=_dict_list(payload.get("todos", payload.get("tasks", []))),
        traces=_dict_list(payload.get("traces", [])),
        memory=dict(payload.get("memory", {})),
        pending_tool_calls=[
            ToolCall(
                id=str(item.get("id", "")),
                name=str(item.get("name", "")),
                arguments=dict(item.get("arguments", {})),
            )
            for item in payload.get("pending_tool_calls", [])
            if isinstance(item, dict)
        ],
        step_count=int(payload.get("step_count", 0)),
        updated_at=payload.get("updated_at"),
    )


def save_session(
    session: SessionState,
    base_dir: str | Path | None = None,
) -> SessionState:
    """Persist a session as JSON using an atomic replace."""
    session = _touch(session)
    path = _session_path(session.session_id, base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)

    payload = _session_to_dict(session)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as tmp:
        json.dump(payload, tmp, ensure_ascii=False, indent=2, sort_keys=True)
        tmp.write("\n")
        temp_name = tmp.name

    Path(temp_name).replace(path)
    return session


def append_message(
    session: SessionState,
    role: MessageRole,
    content: str,
    *,
    name: str | None = None,
) -> SessionState:
    """Append a message to the in-memory session state."""
    if role not in {"system", "user", "assistant", "tool"}:
        raise ValueError("role must be system, user, assistant, or tool")
    if not isinstance(content, str) or not content:
        raise ValueError("content must be a non-empty string")

    session.messages.append(Message(role=role, content=content, name=name))
    return _touch(session)


def append_trace(
    session: SessionState,
    event: str,
    payload: dict[str, Any] | None = None,
    *,
    step: int | None = None,
) -> SessionState:
    """Append a structured trace event to the session state."""
    if not isinstance(event, str) or not event.strip():
        raise ValueError("event must be a non-empty string")
    if payload is not None and not isinstance(payload, dict):
        raise ValueError("payload must be an object")

    trace = {
        "event": event.strip(),
        "session_id": session.session_id,
        "step": session.step_count if step is None else step,
        "payload": payload or {},
        "created_at": _now(),
    }
    session.traces.append(trace)
    return _touch(session)


def recall_memory(session: SessionState, user_input: str) -> dict[str, Any]:
    """Recall memory after user input is appended and before the LLM call.

    This intentionally stays simple for the MVP: it returns durable memory,
    current todos, and the latest conversation/trace context for prompt assembly.
    """
    if not isinstance(user_input, str):
        raise ValueError("user_input must be a string")

    lowered_input = user_input.lower()
    related_todos = [
        dict(todo)
        for todo in session.todos
        if todo.get("status") != "done"
        or any(
            token and token in str(todo).lower()
            for token in lowered_input.split()
        )
    ]

    return {
        "session_id": session.session_id,
        "memory": dict(session.memory),
        "todos": related_todos,
        "recent_messages": [asdict(message) for message in session.messages[-8:]],
        "recent_traces": list(session.traces[-8:]),
        "updated_at": session.updated_at,
    }


def write_memory(session: SessionState, values: dict[str, Any]) -> SessionState:
    """Merge durable memory values into the session state."""
    if not isinstance(values, dict):
        raise ValueError("values must be an object")

    session.memory.update(values)
    return _touch(session)


def _session_dir(base_dir: str | Path | None = None) -> Path:
    if base_dir is not None:
        return Path(base_dir)
    return Path(os.getenv("MINI_AGENT_SESSION_DIR", DEFAULT_SESSION_DIR))


def _session_path(session_id: str, base_dir: str | Path | None = None) -> Path:
    safe_id = _safe_session_id(session_id)
    return _session_dir(base_dir) / f"{safe_id}.json"


def _safe_session_id(session_id: str) -> str:
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")
    return "".join(
        char if char.isalnum() or char in {"-", "_"} else "_"
        for char in session_id.strip()
    )


def _session_to_dict(session: SessionState) -> dict[str, Any]:
    todos = [dict(todo) for todo in session.todos]
    return {
        "session_id": session.session_id,
        "messages": [asdict(message) for message in session.messages],
        "todos": todos,
        "tasks": todos,
        "traces": [dict(trace) for trace in session.traces],
        "memory": dict(session.memory),
        "pending_tool_calls": [
            asdict(tool_call) for tool_call in session.pending_tool_calls
        ],
        "step_count": session.step_count,
        "updated_at": session.updated_at,
    }


def _dict_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [dict(item) for item in value if isinstance(item, dict)]


def _message_role(value: Any) -> MessageRole:
    if value in {"system", "user", "assistant", "tool"}:
        return value
    raise ValueError(f"invalid message role: {value}")


def _touch(session: SessionState) -> SessionState:
    session.updated_at = _now()
    return session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
