from __future__ import annotations

import json
import os
from dataclasses import asdict
from typing import Any, Protocol
from urllib.parse import urlparse

from .types import Message, SessionState


DEFAULT_QWEN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_QWEN_MODEL = "qwen-plus"

SYSTEM_PROMPT = """你是一个最小可用 Agent runtime 的决策器。

你只能输出一个 JSON object，不能输出 Markdown、代码块、解释文字或多余前后缀。
不要使用模型内置 tool calling。工具选择只通过 JSON action 表达，由外部 AgentRuntime 执行。

允许的 JSON action 只有两种：
{"type":"final","answer":"..."}
{"type":"tool_call","tool":"calculator","args":{"expression":"1+1"}}

当需要工具时，tool 必须是可用工具列表里的 name，args 必须符合对应工具参数。
当信息足够回答用户时，输出 final。

严格工具策略：
1. 如果用户要求“查资料 / 搜索 / 调研 / 先查一下相关资料”，必须先输出 mock_search 的 tool_call，不能直接 final。
2. 如果用户要求“创建任务 / 创建 todo / 保存任务”，必须调用 todo 的 create action，不能只在 final 中声称已经创建。
3. 如果用户同时要求查资料和创建任务，执行顺序必须是：先 mock_search，再 todo create，最后 final。
4. 如果用户询问“继续刚才的任务 / 当前进度 / 任务状态”，必须从已有 session 状态选择 todo get 或 todo list，不能当成新问题。
5. 如果用户要求计算，必须调用 calculator。
6. 如果用户要求天气，必须调用 weather。
7. final 只能总结当前 turn 中已经存在的工具结果。没有看到对应工具结果时，禁止声称已经搜索、创建、计算、查询天气或读取任务状态。

示例：
用户：创建一个任务：调研 Agent runtime，并先查一下相关资料
第一步输出：{"type":"tool_call","tool":"mock_search","args":{"query":"Agent runtime","limit":3}}
看到 mock_search 工具结果后输出：{"type":"tool_call","tool":"todo","args":{"action":"create","title":"调研 Agent runtime","details":"基于 mock_search 结果继续调研 Agent runtime","status":"pending"}}
看到 todo 工具结果后输出：{"type":"final","answer":"已创建任务 todo-1，当前状态 pending。"}
"""


class LLMActionError(ValueError):
    """Raised when the model output cannot be normalized into a JSON action."""

    def __init__(self, message: str, raw_output: str | None = None) -> None:
        super().__init__(message)
        self.raw_output = raw_output


class LLMConfigurationError(RuntimeError):
    """Raised when the Qwen client is missing required configuration."""


class LLMClient(Protocol):
    """Protocol for a client that returns JSON agent actions."""

    def complete_action(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: SessionState,
    ) -> str:
        """Return a normalized JSON action string."""
        ...


class MissingQwenConfigLLMClient:
    """Raises when DashScope credentials are absent."""

    def complete_action(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: SessionState,
    ) -> str:
        del messages, tools, session_state
        raise LLMConfigurationError(
            "DASHSCOPE_API_KEY is required to call Qwen. "
            "No local fallback LLM is available."
        )


class QwenLLMClient:
    """DashScope/Bailian Qwen client using the OpenAI-compatible API."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str = DEFAULT_QWEN_BASE_URL,
        model: str = DEFAULT_QWEN_MODEL,
        client: Any | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = _validate_dashscope_base_url(base_url)
        self.model = model
        self.client = client or self._build_openai_compatible_client()

    @classmethod
    def from_env(cls, *, client: Any | None = None) -> QwenLLMClient:
        return cls(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            base_url=os.getenv("QWEN_BASE_URL", DEFAULT_QWEN_BASE_URL),
            model=os.getenv("QWEN_MODEL", DEFAULT_QWEN_MODEL),
            client=client,
        )

    def complete_action(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: SessionState,
    ) -> str:
        """Call Qwen and return a normalized JSON action string."""
        sdk_messages = self._build_messages(messages, tools, session_state)
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=sdk_messages,
                temperature=0,
            )
            raw_output = self._extract_text(completion)
        except Exception as exc:
            raise LLMActionError(f"Qwen request failed: {exc}") from exc

        return normalize_json_action(raw_output)

    def _build_openai_compatible_client(self) -> Any:
        if not self.api_key:
            raise LLMConfigurationError(
                "DASHSCOPE_API_KEY is required for the Qwen OpenAI-compatible API."
            )
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMConfigurationError(
                "openai Python SDK is required for the Qwen compatible client."
            ) from exc

        return OpenAI(api_key=self.api_key, base_url=self.base_url)

    def _build_messages(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        session_state: SessionState,
    ) -> list[dict[str, str]]:
        runtime_context = {
            "available_tools": tools,
            "session": {
                "session_id": session_state.session_id,
                "todos": session_state.todos,
                "memory": session_state.memory,
                "pending_tool_calls": [
                    asdict(call) for call in session_state.pending_tool_calls
                ],
                "step_count": session_state.step_count,
                "updated_at": session_state.updated_at,
            },
        }
        sdk_messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "system",
                "content": "Runtime context JSON:\n"
                + json.dumps(runtime_context, ensure_ascii=False, sort_keys=True),
            },
        ]

        for message in messages:
            if message.role == "tool":
                tool_name = message.name or "unknown"
                sdk_messages.append(
                    {
                        "role": "user",
                        "content": f"Tool result from {tool_name}: {message.content}",
                    }
                )
            else:
                sdk_messages.append(
                    {
                        "role": message.role,
                        "content": message.content,
                    }
                )
        return sdk_messages

    def _extract_text(self, completion: Any) -> str:
        if isinstance(completion, dict):
            content = completion["choices"][0]["message"]["content"]
        else:
            content = completion.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            raise LLMActionError("Qwen returned an empty message.")
        return content.strip()


def build_llm_client_from_env() -> LLMClient:
    """Build the real Qwen client when credentials exist."""
    _load_dotenv_if_available()
    if os.getenv("DASHSCOPE_API_KEY"):
        return QwenLLMClient.from_env()
    return MissingQwenConfigLLMClient()


def normalize_json_action(raw_output: str) -> str:
    """Parse and lightly repair model output into a valid JSON action string."""
    if not isinstance(raw_output, str) or not raw_output.strip():
        raise LLMActionError("模型输出为空，无法解析 JSON action。", raw_output)

    text = _strip_markdown_fence(raw_output.strip())
    candidates = [text]
    extracted = _extract_first_json_object(text)
    if extracted and extracted != text:
        candidates.append(extracted)

    last_error: Exception | None = None
    for candidate in candidates:
        try:
            action = json.loads(candidate)
            normalized = _validate_action(action)
            return json.dumps(
                normalized,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
        except (json.JSONDecodeError, LLMActionError) as exc:
            last_error = exc

    detail = f": {last_error}" if last_error else ""
    raise LLMActionError(
        f"模型输出不是合法 JSON action{detail}",
        raw_output=raw_output,
    )


def _validate_action(action: Any) -> dict[str, Any]:
    if not isinstance(action, dict):
        raise LLMActionError("JSON action 必须是 object。")

    action_type = action.get("type")
    if action_type == "final":
        answer = action.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise LLMActionError("final action 需要非空 answer。")
        return {"type": "final", "answer": answer.strip()}

    if action_type == "tool_call":
        tool = action.get("tool")
        args = action.get("args", {})
        if not isinstance(tool, str) or not tool.strip():
            raise LLMActionError("tool_call action 需要非空 tool。")
        if not isinstance(args, dict):
            raise LLMActionError("tool_call args 必须是 object。")
        return {"type": "tool_call", "tool": tool.strip(), "args": args}

    raise LLMActionError("JSON action type 必须是 final 或 tool_call。")


def _strip_markdown_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if len(lines) >= 3 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return text


def _extract_first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _validate_dashscope_base_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if host != "dashscope.aliyuncs.com":
        raise LLMConfigurationError(
            "QWEN_BASE_URL must point to Aliyun DashScope/Bailian: "
            "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
    return base_url


def _load_dotenv_if_available() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()
