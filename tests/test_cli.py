from __future__ import annotations

from typing import Any

from typer.testing import CliRunner

from mini_agent import cli
from mini_agent.types import AgentResponse


def sample_response() -> AgentResponse:
    return AgentResponse(
        session_id="demo",
        answer="计算结果是 2。",
        traces=[
            {
                "event": "session_loaded",
                "session_id": "demo",
                "step": 0,
                "payload": {"session_id": "demo"},
            },
            {
                "event": "tool_executed",
                "session_id": "demo",
                "step": 1,
                "payload": {
                    "tool": "calculator",
                    "args": {"expression": "1+1"},
                    "result": {
                        "name": "calculator",
                        "ok": True,
                        "content": "2",
                        "data": {"value": 2},
                        "error": None,
                    },
                },
            },
            {
                "event": "final_answer",
                "session_id": "demo",
                "step": 2,
                "payload": {"answer": "计算结果是 2。"},
            },
        ],
    )


def test_format_response_includes_answer_trace_and_tool_calls() -> None:
    output = cli.format_response(sample_response())

    assert "Final Answer\n计算结果是 2。" in output
    assert "Step Trace" in output
    assert "event=session_loaded" in output
    assert "event=tool_executed" in output
    assert "Tool Calls" in output
    assert "tool=calculator" in output
    assert 'args={"expression": "1+1"}' in output
    assert "ok=True" in output


def test_format_response_prints_no_tool_calls_when_absent() -> None:
    response = AgentResponse(
        session_id="demo",
        answer="没有调用工具。",
        traces=[
            {
                "event": "final_answer",
                "session_id": "demo",
                "step": 1,
                "payload": {"answer": "没有调用工具。"},
            }
        ],
    )

    output = cli.format_response(response)

    assert "Final Answer\n没有调用工具。" in output
    assert "Tool Calls\n- none" in output


def test_typer_cli_runs_expected_command_format(monkeypatch: Any) -> None:
    calls: dict[str, Any] = {}

    class FakeMiniAgent:
        def __init__(self, config: Any) -> None:
            calls["config"] = config

        def run_turn(self, session_id: str, user_input: str) -> AgentResponse:
            calls["session_id"] = session_id
            calls["user_input"] = user_input
            return sample_response()

    monkeypatch.setattr(cli, "MiniAgent", FakeMiniAgent)
    runner = CliRunner()

    result = runner.invoke(cli.app, ["--session", "demo", "用户输入"])

    assert result.exit_code == 0
    assert calls["session_id"] == "demo"
    assert calls["user_input"] == "用户输入"
    assert "Final Answer" in result.stdout
    assert "Step Trace" in result.stdout
    assert "Tool Calls" in result.stdout

