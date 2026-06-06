from __future__ import annotations

import json
from typing import Any

import typer

from .agent import MiniAgent
from .config import load_config_from_env
from .types import AgentResponse


app = typer.Typer(
    add_completion=False,
    help="Run one mini-agent turn.",
)


@app.command()
def main(
    user_input: str = typer.Argument(..., help="User input for this turn."),
    session: str = typer.Option(
        "default",
        "--session",
        "-s",
        help="Session id used to load and save agent state.",
    ),
) -> None:
    """Run one agent turn and print answer, trace, and tool calls."""
    agent = MiniAgent(load_config_from_env())
    response = agent.run_turn(session_id=session, user_input=user_input)
    typer.echo(format_response(response))


def format_response(response: AgentResponse) -> str:
    """Format an AgentResponse for terminal output."""
    lines = [
        "Final Answer",
        response.answer,
        "",
        "Step Trace",
    ]
    lines.extend(_format_traces(response.traces))
    lines.extend(["", "Tool Calls"])
    lines.extend(_format_tool_calls(response.traces))
    return "\n".join(lines)


def _format_traces(traces: list[dict[str, Any]]) -> list[str]:
    if not traces:
        return ["- none"]

    lines = []
    for index, trace in enumerate(traces, start=1):
        event = trace.get("event", "unknown")
        step = trace.get("step", "?")
        payload = trace.get("payload", {})
        payload_text = _json(payload)
        lines.append(f"{index}. step={step} event={event} payload={payload_text}")
    return lines


def _format_tool_calls(traces: list[dict[str, Any]]) -> list[str]:
    tool_traces = [
        trace for trace in traces if trace.get("event") == "tool_executed"
    ]
    if not tool_traces:
        return ["- none"]

    lines = []
    for trace in tool_traces:
        payload = trace.get("payload", {})
        result = payload.get("result", {})
        ok = result.get("ok")
        content = result.get("content")
        lines.append(
            "- "
            f"step={trace.get('step', '?')} "
            f"tool={payload.get('tool', 'unknown')} "
            f"args={_json(payload.get('args', {}))} "
            f"ok={ok} "
            f"content={content}"
        )
    return lines


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


if __name__ == "__main__":
    app()
