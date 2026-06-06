from __future__ import annotations

from pathlib import Path


def test_readme_mentions_qwen_stateless_session_ownership() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")

    assert "通义千问 Chat Completions API 是无状态接口" in readme
    assert "本项目自己维护多轮 session" in readme
    assert "$env:DASHSCOPE_API_KEY" in readme
    assert "本机环境变量优先" in readme
    assert "不提供本地 deterministic fallback" in readme
    assert "sk-" not in readme


def test_delivery_docs_exist() -> None:
    assert Path("docs/RECORDING_GUIDE.md").exists()
    assert Path("docs/AI_PROMPTS_AND_SOLUTIONS.md").exists()


def test_recording_guide_is_web_ui_oriented() -> None:
    guide = Path("docs/RECORDING_GUIDE.md").read_text(encoding="utf-8")

    assert "uvicorn mini_agent.web_app:app --reload --port 8000" in guide
    assert "npm run dev" in guide
    assert "http://127.0.0.1:5173" in guide
    assert "加载会话" in guide
    assert "不要在录屏中暴露真实 `DASHSCOPE_API_KEY`" in guide
