from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mini_agent.memory import (
    append_message,
    append_trace,
    load_session,
    recall_memory,
    save_session,
    write_memory,
)
from mini_agent.session import SessionStore
from mini_agent.types import Message, SessionState


def test_load_session_creates_empty_state_with_updated_at(tmp_path: Path) -> None:
    session = load_session("demo", tmp_path)

    assert session.session_id == "demo"
    assert session.messages == []
    assert session.todos == []
    assert session.traces == []
    assert session.updated_at is not None


def test_save_and_load_session_round_trip(tmp_path: Path) -> None:
    session = SessionState(session_id="demo")
    append_message(session, "user", "创建一个看天气的任务")
    session.todos.append(
        {
            "id": "todo-1",
            "title": "Check weather",
            "status": "pending",
        }
    )
    append_trace(session, "session_loaded", {"source": "test"}, step=1)
    write_memory(session, {"city": "Beijing"})

    save_session(session, tmp_path)
    raw_payload = json.loads((tmp_path / "demo.json").read_text(encoding="utf-8"))
    loaded = load_session("demo", tmp_path)

    assert {"messages", "todos", "tasks", "traces", "updated_at"} <= set(raw_payload)
    assert raw_payload["tasks"] == raw_payload["todos"]
    assert loaded.messages == [Message(role="user", content="创建一个看天气的任务")]
    assert loaded.todos == [
        {
            "id": "todo-1",
            "title": "Check weather",
            "status": "pending",
        }
    ]
    assert loaded.traces[0]["event"] == "session_loaded"
    assert loaded.traces[0]["payload"] == {"source": "test"}
    assert loaded.memory == {"city": "Beijing"}
    assert loaded.updated_at is not None


def test_append_message_and_append_trace_validate_inputs() -> None:
    session = SessionState(session_id="demo")

    with pytest.raises(ValueError):
        append_message(session, "bad-role", "hello")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        append_message(session, "user", "")
    with pytest.raises(ValueError):
        append_trace(session, "")
    with pytest.raises(ValueError):
        append_trace(session, "event", [])  # type: ignore[arg-type]


def test_recall_memory_after_user_input_before_llm() -> None:
    session = SessionState(session_id="demo")
    append_message(session, "user", "刚才那个北京天气任务怎么样？")
    session.todos.extend(
        [
            {
                "id": "todo-1",
                "title": "Check Beijing weather",
                "status": "pending",
            },
            {
                "id": "todo-2",
                "title": "Already done",
                "status": "done",
            },
        ]
    )
    write_memory(session, {"preferred_city": "Beijing"})

    recalled = recall_memory(session, "刚才那个北京天气任务怎么样？")

    assert recalled["session_id"] == "demo"
    assert recalled["memory"] == {"preferred_city": "Beijing"}
    assert recalled["recent_messages"][-1]["role"] == "user"
    assert recalled["todos"] == [
        {
            "id": "todo-1",
            "title": "Check Beijing weather",
            "status": "pending",
        }
    ]


def test_session_store_delegates_to_json_memory(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    session = store.load("demo")
    append_message(session, "assistant", "已保存")

    store.save(session)

    assert store.load("demo").messages[-1].content == "已保存"


def test_same_session_id_is_readable_across_processes(tmp_path: Path) -> None:
    session = SessionState(session_id="cross-process")
    append_message(session, "user", "第一轮：创建任务")
    session.todos.append(
        {
            "id": "todo-1",
            "title": "跨进程读取",
            "status": "pending",
        }
    )
    append_trace(session, "session_saved", {"round": 1})
    save_session(session, tmp_path)

    code = (
        "import json;"
        "from mini_agent.memory import load_session;"
        "s=load_session('cross-process');"
        "print(json.dumps({"
        "'message': s.messages[0].content,"
        "'todo': s.todos[0]['title'],"
        "'trace': s.traces[0]['event'],"
        "'updated_at': s.updated_at is not None"
        "}, ensure_ascii=False))"
    )
    env = os.environ.copy()
    env["MINI_AGENT_SESSION_DIR"] = str(tmp_path)
    env["PYTHONPATH"] = str(Path.cwd())

    completed = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        cwd=Path.cwd(),
        env=env,
        capture_output=True,
        text=True,
    )

    payload = json.loads(completed.stdout)
    assert payload == {
        "message": "第一轮：创建任务",
        "todo": "跨进程读取",
        "trace": "session_saved",
        "updated_at": True,
    }
