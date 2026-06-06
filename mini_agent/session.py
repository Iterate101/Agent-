from __future__ import annotations

from pathlib import Path

from .memory import load_session, save_session
from .types import SessionState


class SessionStore:
    """Loads and saves agent session state."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)

    def load(self, session_id: str) -> SessionState:
        """Load an existing session or create a new empty state."""
        return load_session(session_id, self.base_dir)

    def save(self, session: SessionState) -> None:
        """Save the current session state."""
        save_session(session, self.base_dir)
