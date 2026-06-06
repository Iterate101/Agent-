from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from mini_agent.web_app import app


def test_health_endpoint() -> None:
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_endpoint_returns_answer_and_trace(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("MINI_AGENT_SESSION_DIR", str(tmp_path))
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    client = TestClient(app)

    response = client.post(
        "/api/chat",
        json={
            "session_id": "demo",
            "message": "创建一个任务：调研 Agent runtime，并先查一下相关资料",
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["session_id"] == "demo"
    assert "LLM 配置错误" in payload["answer"]
    assert isinstance(payload["trace"], list)
    assert any(
        trace["event"] == "error"
        and trace["payload"].get("error_type") == "LLMConfigurationError"
        for trace in payload["trace"]
    )


def test_session_sessions_and_trace_endpoints(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("MINI_AGENT_SESSION_DIR", str(tmp_path))
    session_payload = {
        "session_id": "demo",
        "messages": [{"role": "user", "content": "hello", "name": None}],
        "todos": [{"id": "todo-1", "title": "Task", "status": "pending"}],
        "tasks": [{"id": "todo-1", "title": "Task", "status": "pending"}],
        "traces": [
            {
                "event": "tool_executed",
                "session_id": "demo",
                "step": 1,
                "payload": {"tool": "todo"},
            }
        ],
        "updated_at": "2026-06-06T00:00:00+00:00",
    }
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "demo.json").write_text(
        json.dumps(session_payload, ensure_ascii=False),
        encoding="utf-8",
    )
    client = TestClient(app)

    session_response = client.get("/api/session/demo")
    sessions_response = client.get("/api/sessions")
    trace_response = client.get("/api/trace/demo")

    assert session_response.status_code == 200
    assert session_response.json()["todos"][0]["id"] == "todo-1"
    assert sessions_response.json() == {
        "sessions": [
            {
                "session_id": "demo",
                "updated_at": "2026-06-06T00:00:00+00:00",
                "message_count": 1,
                "todo_count": 1,
                "trace_count": 1,
            }
        ]
    }
    assert trace_response.json() == {
        "session_id": "demo",
        "trace": session_payload["traces"],
    }


def test_missing_session_returns_404(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MINI_AGENT_SESSION_DIR", str(tmp_path))
    client = TestClient(app)

    response = client.get("/api/session/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "session not found"


def test_cors_allows_local_frontend() -> None:
    client = TestClient(app)

    response = client.options(
        "/api/chat",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
