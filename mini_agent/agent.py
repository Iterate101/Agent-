from __future__ import annotations

from .llm import LLMClient, build_llm_client_from_env
from .runtime import AgentRuntime
from .tools import ToolRegistry
from .types import AgentConfig, AgentResponse


class MiniAgent:
    """Small facade around AgentRuntime."""

    def __init__(
        self,
        config: AgentConfig | None = None,
        llm: LLMClient | None = None,
        tools: ToolRegistry | None = None,
    ) -> None:
        self.config = config or AgentConfig()
        self.runtime = AgentRuntime(
            llm=llm or build_llm_client_from_env(),
            config=self.config,
            tools=tools,
        )

    def run_turn(self, session_id: str, user_input: str) -> AgentResponse:
        """Run one user turn for a session."""
        return self.runtime.run_turn(session_id, user_input)

    def run(self, session_id: str, user_input: str) -> str:
        """Run one user turn and return only the final answer text."""
        return self.run_turn(session_id, user_input).answer
