from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TraceEvent:
    """A single trace event for agent runtime debugging."""

    event: str
    session_id: str
    step: int
    payload: dict[str, Any] = field(default_factory=dict)


class TraceWriter:
    """Writes trace events for a session."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)

    def write(self, event: TraceEvent) -> None:
        """Write one trace event.

        TODO: append JSONL records to the trace file.
        """
        raise NotImplementedError("TODO: implement trace writing")
