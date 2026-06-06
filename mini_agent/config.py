from __future__ import annotations

import os

from .types import AgentConfig


def load_config_from_env() -> AgentConfig:
    """Load runtime configuration from environment variables."""
    _load_dotenv_if_available()
    return AgentConfig(
        session_dir=os.getenv("MINI_AGENT_SESSION_DIR", ".mini_agent_sessions"),
        trace_dir=os.getenv("MINI_AGENT_TRACE_DIR", ".mini_agent_traces"),
        model=os.getenv("QWEN_MODEL", "qwen-plus"),
        max_steps=int(os.getenv("MINI_AGENT_MAX_STEPS", "6")),
    )


def _load_dotenv_if_available() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()
