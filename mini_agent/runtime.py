from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from .llm import LLMActionError, LLMClient, LLMConfigurationError
from .memory import (
    append_message,
    append_trace,
    load_session,
    recall_memory,
    save_session,
)
from .tools import ToolRegistry, build_tool_registry
from .types import AgentConfig, AgentResponse, SessionState


class AgentRuntime:
    """Runs one turn of the minimal agent loop."""

    def __init__(
        self,
        llm: LLMClient,
        config: AgentConfig | None = None,
        tools: ToolRegistry | None = None,
    ) -> None:
        self.llm = llm
        self.config = config or AgentConfig()
        self.tools = tools or build_tool_registry()
        self.max_steps = max(1, min(self.config.max_steps, 6))

    def run_turn(self, session_id: str, user_input: str) -> AgentResponse:
        """Run one user turn and persist the resulting session state."""
        session: SessionState | None = None
        turn_trace_start = 0
        try:
            session = load_session(session_id, self.config.session_dir)
            turn_trace_start = len(session.traces)
            append_trace(session, "session_loaded", {"session_id": session_id})
            append_message(session, "user", user_input)
            append_trace(
                session,
                "user_message_appended",
                {"content": user_input},
            )

            for _ in range(self.max_steps):
                step = session.step_count + 1
                session.step_count = step
                try:
                    memory = recall_memory(session, user_input)
                    append_trace(
                        session,
                        "memory_recalled",
                        {
                            "message_count": len(memory["recent_messages"]),
                            "todo_count": len(memory["todos"]),
                        },
                        step=step,
                    )
                    raw_action = self.llm.complete_action(
                        messages=session.messages,
                        tools=self.tools.specs(),
                        session_state=session,
                    )
                    append_trace(
                        session,
                        "llm_action_received",
                        {"raw_action": raw_action},
                        step=step,
                    )
                    action = self._parse_action(raw_action)

                    if action["type"] == "final":
                        answer = action["answer"]
                        final_error = self._final_policy_error(
                            session=session,
                            user_input=user_input,
                        )
                        if final_error is not None:
                            append_trace(
                                session,
                                "final_rejected",
                                {
                                    "answer": answer,
                                    "reason": final_error,
                                },
                                step=step,
                            )
                            append_message(
                                session,
                                "system",
                                (
                                    "Previous final action was rejected by runtime "
                                    f"policy: {final_error}. Return the next missing "
                                    "tool_call JSON action only."
                                ),
                            )
                            continue

                        append_message(session, "assistant", answer)
                        append_trace(
                            session,
                            "final_answer",
                            {"answer": answer},
                            step=step,
                        )
                        save_session(session, self.config.session_dir)
                        return AgentResponse(
                            session_id=session.session_id,
                            answer=answer,
                            traces=self._turn_traces(session, turn_trace_start),
                        )

                    self._run_tool_call(session, action, step)
                except Exception as exc:
                    append_trace(
                        session,
                        "error",
                        self._error_payload(exc, stage="runtime_step"),
                        step=step,
                    )
                    answer = self._answer_for_error(exc)
                    append_message(session, "assistant", answer)
                    save_session(session, self.config.session_dir)
                    return AgentResponse(
                        session_id=session.session_id,
                        answer=answer,
                        traces=self._turn_traces(session, turn_trace_start),
                    )

            answer = f"已达到 max_steps={self.max_steps}，为安全起见停止执行。"
            append_trace(
                session,
                "max_steps_reached",
                {"max_steps": self.max_steps},
                step=session.step_count,
            )
            append_message(session, "assistant", answer)
            save_session(session, self.config.session_dir)
            return AgentResponse(
                session_id=session.session_id,
                answer=answer,
                traces=self._turn_traces(session, turn_trace_start),
                max_steps_reached=True,
            )
        except Exception as exc:
            if session is None:
                session = SessionState(session_id=session_id)
            append_trace(
                session,
                "error",
                self._error_payload(exc, stage="run_turn"),
            )
            answer = self._answer_for_error(exc)
            try:
                append_message(session, "assistant", answer)
                save_session(session, self.config.session_dir)
            except Exception:
                pass
            return AgentResponse(
                session_id=session.session_id,
                answer=answer,
                traces=self._turn_traces(session, turn_trace_start),
            )

    def _run_tool_call(
        self,
        session: SessionState,
        action: dict[str, Any],
        step: int,
    ) -> None:
        tool_name = action["tool"]
        args = action["args"]
        if tool_name not in self.tools:
            append_trace(
                session,
                "tool_missing",
                {"tool": tool_name, "args": args},
                step=step,
            )
        result = self.tools.call(tool_name, args, session)
        append_trace(
            session,
            "tool_executed",
            {
                "tool": tool_name,
                "args": args,
                "result": asdict(result),
            },
            step=step,
        )
        append_message(
            session,
            "tool",
            json.dumps(asdict(result), ensure_ascii=False, sort_keys=True),
            name=tool_name,
        )

    def _parse_action(self, raw_action: str | dict[str, Any]) -> dict[str, Any]:
        if isinstance(raw_action, str):
            try:
                action = json.loads(raw_action)
            except json.JSONDecodeError as exc:
                raise LLMActionError(
                    "模型输出不是合法 JSON action。",
                    raw_output=raw_action,
                ) from exc
        elif isinstance(raw_action, dict):
            action = raw_action
        else:
            raise ValueError("LLM action must be a JSON object")

        if not isinstance(action, dict):
            raise ValueError("LLM action must be a JSON object")

        action_type = action.get("type")
        if action_type == "final":
            answer = action.get("answer")
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("final action requires a non-empty answer")
            return {"type": "final", "answer": answer.strip()}

        if action_type == "tool_call":
            tool = action.get("tool")
            args = action.get("args", {})
            if not isinstance(tool, str) or not tool.strip():
                raise ValueError("tool_call action requires a non-empty tool")
            if not isinstance(args, dict):
                raise ValueError("tool_call args must be an object")
            return {
                "type": "tool_call",
                "tool": tool.strip(),
                "args": args,
            }

        raise ValueError("LLM action type must be final or tool_call")

    def _error_payload(self, exc: Exception, *, stage: str) -> dict[str, Any]:
        payload = {
            "stage": stage,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        raw_output = getattr(exc, "raw_output", None)
        if raw_output:
            payload["raw_output"] = raw_output
        return payload

    def _answer_for_error(self, exc: Exception) -> str:
        if isinstance(exc, LLMActionError):
            return f"模型输出不是合法 JSON action，已安全停止：{exc}"
        if isinstance(exc, LLMConfigurationError):
            return f"LLM 配置错误，无法调用通义千问：{exc}"
        return "执行过程中出现异常，已安全停止。"

    def _final_policy_error(
        self,
        session: SessionState,
        user_input: str,
    ) -> str | None:
        required_tools = self._required_tools_for_input(user_input)
        if not required_tools:
            return None

        executed_tools = self._tool_names_after_last_user(session)
        missing_tools = [
            tool for tool in required_tools if tool not in executed_tools
        ]
        if not missing_tools:
            return None

        return (
            "the user request requires tool calls before final: "
            + ", ".join(missing_tools)
        )

    def _required_tools_for_input(self, user_input: str) -> list[str]:
        required: list[str] = []
        text = user_input.lower()

        if any(token in user_input for token in ("查资料", "搜索", "先查", "相关资料")):
            required.append("mock_search")
        if "调研" in user_input and "agent runtime" in text:
            required.append("mock_search")
        if any(token in user_input for token in ("创建任务", "创建一个任务", "创建 todo", "保存任务")):
            required.append("todo")
        if "继续" in user_input and any(token in user_input for token in ("任务", "进度", "状态")):
            required.append("todo")
        if any(token in user_input for token in ("计算", "算一下")):
            required.append("calculator")
        if "天气" in user_input:
            required.append("weather")

        return list(dict.fromkeys(required))

    def _tool_names_after_last_user(self, session: SessionState) -> list[str]:
        last_user_index = -1
        for index, message in enumerate(session.messages):
            if message.role == "user":
                last_user_index = index
        return [
            message.name or ""
            for message in session.messages[last_user_index + 1 :]
            if message.role == "tool"
        ]

    def _turn_traces(
        self,
        session: SessionState,
        turn_trace_start: int,
    ) -> list[dict[str, Any]]:
        return list(session.traces[turn_trace_start:])
