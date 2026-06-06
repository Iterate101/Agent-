from __future__ import annotations

from typing import Any

from mini_agent.types import SessionState

from .base import (
    BaseTool,
    ToolResult,
    ToolSpec,
    optional_int,
    required_string,
)


MOCK_DOCUMENTS: tuple[dict[str, str], ...] = (
    {
        "title": "Mini Agent runtime design",
        "snippet": "A minimal agent loop should load session state, choose tools, execute them, and save traces.",
        "url": "mock://docs/mini-agent-runtime",
    },
    {
        "title": "Weather reminder workflow",
        "snippet": "For outdoor tasks, check the mock weather before updating todo state.",
        "url": "mock://docs/weather-reminder",
    },
    {
        "title": "Calculator safety notes",
        "snippet": "Use an AST allowlist for arithmetic instead of eval.",
        "url": "mock://docs/calculator-safety",
    },
    {
        "title": "Todo task states",
        "snippet": "Todos can be pending, in_progress, done, or canceled across sessions.",
        "url": "mock://docs/todo-states",
    },
)


class MockSearchTool(BaseTool):
    """Searches a small local mock corpus."""

    spec = ToolSpec(
        name="mock_search",
        description="Search local mock documents and return matching snippets.",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 5},
            },
            "required": ["query"],
        },
    )

    def validate_args(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "query": required_string(arguments, "query"),
            "limit": optional_int(arguments, "limit", 3, minimum=1, maximum=5),
        }

    def _run(
        self,
        arguments: dict[str, Any],
        session: SessionState,
    ) -> ToolResult:
        del session
        query = arguments["query"]
        limit = arguments["limit"]
        terms = [term for term in query.lower().split() if term]

        results = []
        for document in MOCK_DOCUMENTS:
            haystack = " ".join(
                [document["title"], document["snippet"], document["url"]]
            ).lower()
            if query.lower() in haystack or all(term in haystack for term in terms):
                results.append(dict(document))
            if len(results) >= limit:
                break

        return self.success(
            content=f"Found {len(results)} mock result(s).",
            data={
                "query": query,
                "results": results,
            },
        )

