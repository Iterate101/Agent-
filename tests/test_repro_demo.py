from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


FIRST_TURN = "创建一个任务：调研 Agent runtime，并先查一下相关资料"


def run_cli_without_key(tmp_path: Path, user_input: str) -> str:
    env = os.environ.copy()
    env["MINI_AGENT_SESSION_DIR"] = str(tmp_path)
    env.pop("DASHSCOPE_API_KEY", None)
    env["PYTHONPATH"] = str(Path.cwd())
    env["PYTHONIOENCODING"] = "utf-8"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "mini_agent.cli",
            "--session",
            "demo",
            user_input,
        ],
        check=True,
        cwd=Path.cwd(),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout


def test_cli_without_dashscope_key_does_not_use_local_llm_fallback(
    tmp_path: Path,
) -> None:
    output = run_cli_without_key(tmp_path, FIRST_TURN)
    session_path = tmp_path / "demo.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))

    assert "LLM 配置错误" in output
    assert "tool=mock_search" not in output
    assert "tool=todo" not in output
    assert session["todos"] == []
    assert any(
        trace["event"] == "error"
        and trace["payload"]["error_type"] == "LLMConfigurationError"
        for trace in session["traces"]
    )
