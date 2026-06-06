from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .agent import MiniAgent
from .config import load_config_from_env


app = FastAPI(title="mini-agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    trace: list[dict[str, Any]]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    agent = MiniAgent(load_config_from_env())
    response = agent.run_turn(
        session_id=request.session_id,
        user_input=request.message,
    )
    return ChatResponse(
        session_id=response.session_id,
        answer=response.answer,
        trace=response.traces,
    )


@app.get("/api/session/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    return _read_session_payload(session_id)


@app.get("/api/sessions")
def list_sessions() -> dict[str, list[dict[str, Any]]]:
    session_dir = _session_dir()
    if not session_dir.exists():
        return {"sessions": []}

    sessions = []
    for path in sorted(session_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        sessions.append(
            {
                "session_id": payload.get("session_id", path.stem),
                "updated_at": payload.get("updated_at"),
                "message_count": len(payload.get("messages", [])),
                "todo_count": len(payload.get("todos", payload.get("tasks", []))),
                "trace_count": len(payload.get("traces", [])),
            }
        )
    return {"sessions": sessions}


@app.get("/api/trace/{session_id}")
def get_trace(session_id: str) -> dict[str, Any]:
    payload = _read_session_payload(session_id)
    return {
        "session_id": payload.get("session_id", session_id),
        "trace": payload.get("traces", []),
    }


def _read_session_payload(session_id: str) -> dict[str, Any]:
    path = _session_path(session_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="session not found")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="session file is invalid") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=500, detail="session payload is invalid")
    return payload


def _session_dir() -> Path:
    return Path(os.getenv("MINI_AGENT_SESSION_DIR", ".mini_agent_sessions"))


def _session_path(session_id: str) -> Path:
    safe_id = _safe_session_id(session_id)
    return _session_dir() / f"{safe_id}.json"


def _safe_session_id(session_id: str) -> str:
    if not session_id.strip():
        raise HTTPException(status_code=400, detail="session_id is required")
    return "".join(
        char if char.isalnum() or char in {"-", "_"} else "_"
        for char in session_id.strip()
    )

