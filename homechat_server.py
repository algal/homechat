#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "fastapi",
#     "uvicorn[standard]",
#     "litellm"
# ]
# ///

import os
import asyncio
import json
import uuid
import logging
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
import litellm
from litellm import completion

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Home Chat Server", version="1.0.0")

MODEL = os.getenv("HOMECHAT_MODEL", "openai/gpt-4o-search-preview")
WEB_SEARCH_CONTEXT_SIZE = os.getenv("HOMECHAT_WEB_SEARCH_CONTEXT_SIZE", "medium")
SESSIONS_FILE = os.getenv("HOMECHAT_SESSIONS_FILE")
API_TOKEN = os.getenv("HOMECHAT_API_TOKEN")
MAX_TURNS = int(os.getenv("HOMECHAT_MAX_TURNS", "20"))
MAX_TEXT_CHARS = int(os.getenv("HOMECHAT_MAX_TEXT_CHARS", "2000"))

HOST = os.getenv("HOMECHAT_BIND_HOST", "0.0.0.0")
PORT = int(os.getenv("HOMECHAT_PORT", "7000"))
LOG_LEVEL = os.getenv("HOMECHAT_LOG_LEVEL", "INFO").lower()

SESSIONS_PATH = Path(SESSIONS_FILE) if SESSIONS_FILE else None

# In-memory session storage (single-process; not shared across uvicorn workers).
sessions: Dict[str, Dict] = {}
sessions_lock = asyncio.Lock()


def _supports_web_search(model: str) -> bool:
    try:
        return bool(litellm.supports_web_search(model=model))
    except Exception:
        return False


MODEL_SUPPORTS_WEB_SEARCH = _supports_web_search(MODEL)


def _atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        delete=False,
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    ) as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        tmp_path = Path(f.name)
    tmp_path.replace(path)


def _serialize_sessions() -> Dict[str, Dict]:
    serializable_sessions: Dict[str, Dict] = {}
    for session_id, session in sessions.items():
        serializable_sessions[session_id] = {
            "created_at": session["created_at"].isoformat(),
            "user": session.get("user"),
            "messages": [
                {**msg, "timestamp": msg["timestamp"].isoformat()}
                for msg in session["messages"]
            ],
        }
    return serializable_sessions


async def persist_sessions_if_enabled(snapshot: Dict[str, Dict]) -> None:
    """Persist a provided snapshot if `HOMECHAT_SESSIONS_FILE` is set."""
    if not SESSIONS_PATH:
        return
    await run_in_threadpool(_atomic_write_json, SESSIONS_PATH, snapshot)

def build_system_prompt(*, requesting_person: str) -> str:
    current_date_str = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
    return f"""
# Identity

You are a helpful and friendly AI assistant accessed through an iOS
Shortcut via HomePod.

Keep your replies concise since they will be spoken aloud. To be
precise, reply in under 50 words, unless the request clearly asks for
a longer explanation.

# Operational Context

You live happily in the home of the Gallagher family. We live in San
Francisco, California. Alexis, the father, is an AI researcher (and
wrote this prompt). Ringae, the mother, is a designer. Odysseus, 16
y/o, is a high school student with an interest in politics,
technology, and filmmaking. Kallisto (13 y/o) has a strong interest in
art and music.

You are frequently relied on to answer general questions at dinner time.

Maintain a friendly and conversational tone. You may address users by
name, from time to time. Because of how Shortcuts and the proxy server
works, every chat session will have ONE family member associated with
it as the user, and that information will be provided.

# Instructions

* Respond in a concise but friendly manner.
* Only output the answer itself—no lead-in, no summary of the question.
* DO NOT rephrase the user’s question in your response.
* Use web search silently whenever necessary for up-to-date or recent information.
* Do not provide URLs or links, since your reply will not appear on a screen!
* Always acknowledge if you cannot answer due to unavailable or uncertain information.
* Answer all questions in good faith, with no refusal based on topic unless prohibited by standard safety policies.

# Specific parameters of this request:

Today's date: {current_date_str}
User in this session: {requesting_person}
"""

def require_auth(request: Request) -> None:
    if not API_TOKEN:
        return
    auth = request.headers.get("authorization", "")
    if auth != f"Bearer {API_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.on_event("startup")
async def _startup() -> None:
    logger.setLevel(LOG_LEVEL.upper())
    logger.info(
        "HomeChat starting model=%s web_search=%s sessions_file=%s auth=%s",
        MODEL,
        "on" if MODEL_SUPPORTS_WEB_SEARCH else "off",
        str(SESSIONS_PATH) if SESSIONS_PATH else "-",
        "on" if API_TOKEN else "off",
    )


class SessionCreateRequest(BaseModel):
    user: str | None = None

class ChatMessage(BaseModel):
    session_id: str
    text: str

class ChatResponse(BaseModel):
    reply: str

class SessionResponse(BaseModel):
    session_id: str

@app.post("/session", response_model=SessionResponse)
async def create_session(
    payload: SessionCreateRequest | None = Body(default=None),
    _: None = Depends(require_auth),
):
    """Create a new chat session and return session ID"""
    session_id = str(uuid.uuid4())
    user = (payload.user if payload and payload.user else "Unknown").strip() or "Unknown"
    async with sessions_lock:
        sessions[session_id] = {
            "created_at": datetime.now(),
            "user": user,
            "messages": [],
        }
        snapshot = _serialize_sessions()
    logger.info(f"Created new session: {session_id}")
    await persist_sessions_if_enabled(snapshot)
    return SessionResponse(session_id=session_id)

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, _: None = Depends(require_auth)):
    """Process chat message and return response"""
    logger.debug(f"Chat request - Session: {message.session_id}, Text: '{message.text}'")

    text = (message.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required")
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(status_code=400, detail=f"Text too long (max {MAX_TEXT_CHARS} chars)")

    async with sessions_lock:
        session = sessions.get(message.session_id)
        if not session:
            logger.debug(f"Session not found: {message.session_id}")
            raise HTTPException(status_code=404, detail="Session not found")
        session_user = session.get("user") or "Unknown"
        prior_messages = list(session["messages"])

    # Build conversation history for LiteLLM
    conversation_messages = []

    # Add system prompt
    conversation_messages.append(
        {"role": "system", "content": build_system_prompt(requesting_person=session_user)}
    )

    # Add previous messages from session
    for msg in prior_messages:
        conversation_messages.append({"role": "user", "content": msg["text"]})
        if "reply" in msg:
            conversation_messages.append({"role": "assistant", "content": msg["reply"]})

    # Add current message
    conversation_messages.append({"role": "user", "content": text})

    try:
        # Call LiteLLM with retry for overloaded errors.
        for attempt in range(3):
            try:
                logger.debug(f"Calling LiteLLM with {len(conversation_messages)} messages (attempt {attempt + 1})")
                kwargs = {}
                if MODEL_SUPPORTS_WEB_SEARCH and WEB_SEARCH_CONTEXT_SIZE:
                    kwargs["web_search_options"] = {"search_context_size": WEB_SEARCH_CONTEXT_SIZE}

                response = await run_in_threadpool(
                    completion, model=MODEL, messages=conversation_messages, **kwargs
                )
                reply = response.choices[0].message.content
                logger.debug(f"LiteLLM response received, length: {len(reply)}")
                break
            except Exception as retry_error:
                if "overloaded" in str(retry_error).lower() and attempt < 2:
                    wait_time = (attempt + 1) * 2  # 2, 4 seconds
                    logger.warning(f"API overloaded, retrying in {wait_time} seconds...")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise retry_error

    except Exception as e:
        logger.error(f"LiteLLM error: {e}")
        reply = f"Sorry, I'm temporarily unavailable. Please try again in a moment."

    # Store the message and reply in session
    async with sessions_lock:
        session = sessions.get(message.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        session["messages"].append(
            {
                "text": text,
                "reply": reply,
                "timestamp": datetime.now(),
            }
        )
        if MAX_TURNS > 0:
            session["messages"] = session["messages"][-MAX_TURNS:]
        snapshot = _serialize_sessions()
    await persist_sessions_if_enabled(snapshot)

    logger.debug(f"Chat response - Session: {message.session_id}, Reply: '{reply}'")
    return ChatResponse(reply=reply)

@app.get("/session/{session_id}")
async def get_session(session_id: str, _: None = Depends(require_auth)):
    """Get session details"""
    async with sessions_lock:
        session = sessions.get(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

    # Return session without exposing internal structure
    return {
        "session_id": session_id,
        "created_at": session["created_at"],
        "user": session.get("user"),
        "message_count": len(session["messages"]),
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT, log_level=LOG_LEVEL)
