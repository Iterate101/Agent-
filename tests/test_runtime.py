from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mini_agent.memory import load_session
from mini_agent.runtime import AgentRuntime
from mini_agent.types import AgentConfig, Message


class FakeLLM:
    def __init__(self, actions: list[str | dict[str, Any]]) -> None:
        self.actions = list(actions)
        self.calls: list[dict[str, Any]] = []

    def complete_action(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: Any,
    ) -> str | dict[str, Any]:
        self.calls.append(
            {
                "messages": list(messages),
                "tools": tools,
                "session_state": session_state,
                "last_message_content": messages[-1].content,
            }
        )
        if self.actions:
            return self.actions.pop(0)
        return {"type": "final", "answer": "done"}


class RaisingLLM:
    def complete_action(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: Any,
    ) -> str:
        del messages, tools, session_state
        raise RuntimeError("llm failed")


def runtime_with(
    tmp_path: Path,
    llm: Any,
    *,
    max_steps: int = 6,
) -> AgentRuntime:
    return AgentRuntime(
        llm=llm,
        config=AgentConfig(session_dir=str(tmp_path), max_steps=max_steps),
    )


def test_run_turn_final_saves_session_and_returns_trace(tmp_path: Path) -> None:
    llm = FakeLLM([{"type": "final", "answer": "你好，已完成。"}])
    runtime = runtime_with(tmp_path, llm)

    response = runtime.run_turn("demo", "你好")
    session = load_session("demo", tmp_path)

    assert response.answer == "你好，已完成。"
    assert response.session_id == "demo"
    assert response.traces[-1]["event"] == "final_answer"
    assert [message.role for message in session.messages] == ["user", "assistant"]
    assert session.messages[-1].content == "你好，已完成。"
    assert llm.calls[0]["last_message_content"] == "你好"


def test_run_turn_executes_tool_and_continues_to_final(tmp_path: Path) -> None:
    llm = FakeLLM(
        [
            {
                "type": "tool_call",
                "tool": "calculator",
                "args": {"expression": "1 + 1"},
            },
            {"type": "final", "answer": "计算结果是 2。"},
        ]
    )
    runtime = runtime_with(tmp_path, llm)

    response = runtime.run_turn("math", "算一下 1+1")
    session = load_session("math", tmp_path)
    tool_message = session.messages[1]
    tool_payload = json.loads(tool_message.content)

    assert response.answer == "计算结果是 2。"
    assert len(llm.calls) == 2
    assert tool_message.role == "tool"
    assert tool_message.name == "calculator"
    assert tool_payload["ok"] is True
    assert tool_payload["data"]["value"] == 2
    assert any(trace["event"] == "tool_executed" for trace in response.traces)


def test_runtime_rejects_final_when_required_tools_were_not_called(
    tmp_path: Path,
) -> None:
    llm = FakeLLM(
        [
            {"type": "final", "answer": "我已经搜索并创建任务。"},
            {
                "type": "tool_call",
                "tool": "mock_search",
                "args": {"query": "Agent runtime", "limit": 1},
            },
            {
                "type": "tool_call",
                "tool": "todo",
                "args": {
                    "action": "create",
                    "title": "调研 Agent runtime",
                    "details": "基于搜索结果继续调研",
                    "status": "pending",
                },
            },
            {"type": "final", "answer": "已创建任务 todo-1，当前状态 pending。"},
        ]
    )
    runtime = runtime_with(tmp_path, llm)

    response = runtime.run_turn(
        "guard",
        "创建一个任务：调研 Agent runtime，并先查一下相关资料",
    )
    session = load_session("guard", tmp_path)

    assert response.answer == "已创建任务 todo-1，当前状态 pending。"
    assert any(trace["event"] == "final_rejected" for trace in response.traces)
    assert [
        trace["payload"]["tool"]
        for trace in response.traces
        if trace["event"] == "tool_executed"
    ] == ["mock_search", "todo"]
    assert session.todos[0]["id"] == "todo-1"


def test_unknown_tool_is_traced_and_returned_to_llm(tmp_path: Path) -> None:
    llm = FakeLLM(
        [
            {"type": "tool_call", "tool": "missing", "args": {}},
            {"type": "final", "answer": "工具不存在，已停止。"},
        ]
    )
    runtime = runtime_with(tmp_path, llm)

    response = runtime.run_turn("unknown-tool", "调用不存在的工具")
    session = load_session("unknown-tool", tmp_path)
    tool_payload = json.loads(session.messages[1].content)

    assert response.answer == "工具不存在，已停止。"
    assert tool_payload["ok"] is False
    assert tool_payload["error"] == "unknown_tool"
    assert any(trace["event"] == "tool_missing" for trace in response.traces)


def test_run_turn_stops_safely_when_max_steps_reached(tmp_path: Path) -> None:
    llm = FakeLLM(
        [
            {
                "type": "tool_call",
                "tool": "calculator",
                "args": {"expression": "1 + 1"},
            },
            {
                "type": "tool_call",
                "tool": "calculator",
                "args": {"expression": "2 + 2"},
            },
        ]
    )
    runtime = runtime_with(tmp_path, llm, max_steps=2)

    response = runtime.run_turn("limit", "一直计算")
    session = load_session("limit", tmp_path)

    assert response.max_steps_reached is True
    assert "max_steps=2" in response.answer
    assert session.messages[-1].role == "assistant"
    assert session.messages[-1].content == response.answer
    assert response.traces[-1]["event"] == "max_steps_reached"


def test_invalid_llm_json_action_records_error_trace(tmp_path: Path) -> None:
    llm = FakeLLM(["{bad json"])
    runtime = runtime_with(tmp_path, llm)

    response = runtime.run_turn("bad-json", "触发坏 JSON")
    session = load_session("bad-json", tmp_path)
    error_trace = response.traces[-1]

    assert response.answer.startswith("模型输出不是合法 JSON action")
    assert error_trace["event"] == "error"
    assert error_trace["payload"]["error_type"] == "LLMActionError"
    assert error_trace["payload"]["raw_output"] == "{bad json"
    assert session.messages[-1].content == response.answer


def test_llm_exception_records_error_trace(tmp_path: Path) -> None:
    runtime = runtime_with(tmp_path, RaisingLLM())

    response = runtime.run_turn("llm-error", "触发异常")

    assert response.answer == "执行过程中出现异常，已安全停止。"
    assert response.traces[-1]["event"] == "error"
    assert response.traces[-1]["payload"]["error"] == "llm failed"


def test_runtime_caps_configured_max_steps_at_six(tmp_path: Path) -> None:
    llm = FakeLLM(
        [
            {
                "type": "tool_call",
                "tool": "calculator",
                "args": {"expression": "1 + 1"},
            }
        ]
        * 7
    )
    runtime = runtime_with(tmp_path, llm, max_steps=99)

    response = runtime.run_turn("cap", "不要超过六步")

    assert response.max_steps_reached is True
    assert "max_steps=6" in response.answer
    assert len(llm.calls) == 6
