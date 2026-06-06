from __future__ import annotations

import json
from typing import Any

import pytest

from mini_agent.llm import (
    DEFAULT_QWEN_BASE_URL,
    DEFAULT_QWEN_MODEL,
    LLMActionError,
    LLMConfigurationError,
    MissingQwenConfigLLMClient,
    QwenLLMClient,
    build_llm_client_from_env,
    normalize_json_action,
)
from mini_agent.types import Message, SessionState


class FakeMessage:
    def __init__(self, content: str) -> None:
        self.content = content


class FakeChoice:
    def __init__(self, content: str) -> None:
        self.message = FakeMessage(content)


class FakeCompletion:
    def __init__(self, content: str) -> None:
        self.choices = [FakeChoice(content)]


class FakeCompletions:
    def __init__(self, content: str) -> None:
        self.content = content
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> FakeCompletion:
        self.calls.append(kwargs)
        return FakeCompletion(self.content)


class FakeChat:
    def __init__(self, content: str) -> None:
        self.completions = FakeCompletions(content)


class FakeOpenAICompatibleClient:
    def __init__(self, content: str) -> None:
        self.chat = FakeChat(content)


def test_normalize_json_action_accepts_clean_final() -> None:
    normalized = normalize_json_action('{"type":"final","answer":"ok"}')

    assert json.loads(normalized) == {"type": "final", "answer": "ok"}


def test_normalize_json_action_repairs_markdown_fenced_json() -> None:
    normalized = normalize_json_action(
        '```json\n{"type":"tool_call","tool":"calculator","args":{"expression":"1+1"}}\n```'
    )

    assert json.loads(normalized) == {
        "type": "tool_call",
        "tool": "calculator",
        "args": {"expression": "1+1"},
    }


def test_normalize_json_action_extracts_first_json_object() -> None:
    normalized = normalize_json_action(
        '好的：{"type":"final","answer":"已经完成"} 请查看。'
    )

    assert json.loads(normalized) == {"type": "final", "answer": "已经完成"}


def test_normalize_json_action_rejects_invalid_output() -> None:
    with pytest.raises(LLMActionError) as exc_info:
        normalize_json_action("not json")

    assert exc_info.value.raw_output == "not json"
    assert "不是合法 JSON action" in str(exc_info.value)


def test_qwen_client_uses_dashscope_openai_compatible_chat_completions() -> None:
    fake_client = FakeOpenAICompatibleClient(
        '```json\n{"type":"final","answer":"来自通义千问"}\n```'
    )
    client = QwenLLMClient(
        api_key="dashscope-key",
        base_url=DEFAULT_QWEN_BASE_URL,
        model=DEFAULT_QWEN_MODEL,
        client=fake_client,
    )

    action = client.complete_action(
        messages=[Message(role="user", content="你好")],
        tools=[{"name": "calculator", "parameters": {}}],
        session_state=SessionState(session_id="demo"),
    )
    call = fake_client.chat.completions.calls[0]

    assert json.loads(action) == {"type": "final", "answer": "来自通义千问"}
    assert call["model"] == "qwen-plus"
    assert call["temperature"] == 0
    assert "dashscope.aliyuncs.com" in client.base_url
    assert "tools" not in call
    assert call["messages"][0]["role"] == "system"
    assert "只能输出一个 JSON object" in call["messages"][0]["content"]
    assert "必须先输出 mock_search" in call["messages"][0]["content"]
    assert "必须调用 todo 的 create action" in call["messages"][0]["content"]
    assert "禁止声称已经搜索、创建、计算、查询天气或读取任务状态" in call["messages"][0]["content"]


def test_qwen_client_reads_environment_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_client = FakeOpenAICompatibleClient('{"type":"final","answer":"ok"}')
    monkeypatch.setenv("DASHSCOPE_API_KEY", "dashscope-key")
    monkeypatch.delenv("QWEN_BASE_URL", raising=False)
    monkeypatch.delenv("QWEN_MODEL", raising=False)

    client = QwenLLMClient.from_env(client=fake_client)

    assert client.api_key == "dashscope-key"
    assert client.base_url == DEFAULT_QWEN_BASE_URL
    assert client.model == DEFAULT_QWEN_MODEL


def test_missing_key_builds_error_client_not_local_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)

    client = build_llm_client_from_env()

    assert isinstance(client, MissingQwenConfigLLMClient)
    with pytest.raises(LLMConfigurationError):
        client.complete_action(
            messages=[Message(role="user", content="hello")],
            tools=[],
            session_state=SessionState(session_id="demo"),
        )


def test_qwen_client_rejects_openai_official_base_url() -> None:
    with pytest.raises(LLMConfigurationError):
        QwenLLMClient(
            api_key="dashscope-key",
            base_url="https://api.openai.com/v1",
            client=FakeOpenAICompatibleClient('{"type":"final","answer":"no"}'),
        )


def test_qwen_client_rejects_non_dashscope_base_url() -> None:
    with pytest.raises(LLMConfigurationError):
        QwenLLMClient(
            api_key="dashscope-key",
            base_url="https://example.com/compatible-mode/v1",
            client=FakeOpenAICompatibleClient('{"type":"final","answer":"no"}'),
        )
