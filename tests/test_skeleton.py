from pathlib import Path

from mini_agent import AgentConfig, MiniAgent
from mini_agent.tools import REQUIRED_TOOL_NAMES


def test_package_exports_agent_and_config() -> None:
    agent = MiniAgent(AgentConfig(max_steps=1))

    assert agent.config.max_steps == 1


def test_required_tool_names_are_declared() -> None:
    assert set(REQUIRED_TOOL_NAMES) == {
        "calculator",
        "mock_search",
        "todo",
        "weather",
    }


def test_requirements_do_not_include_forbidden_agent_frameworks() -> None:
    requirements = Path("requirements.txt").read_text(encoding="utf-8").lower()

    forbidden = [
        "langchain",
        "autogen",
        "crewai",
        "openhands",
        "llamaindex",
        "llama-index",
        "openai-agents",
    ]

    assert all(package not in requirements for package in forbidden)

