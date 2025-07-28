#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "fastapi",
#     "uvicorn[standard]",
# ]
# ///

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uuid
from typing import Dict
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = FastAPI(title="Shortcut Chat Server", version="1.0.0")

# In-memory session storage (use Redis/database in production)
sessions: Dict[str, Dict] = {}

class ChatMessage(BaseModel):
    session_id: str
    text: str

class ChatResponse(BaseModel):
    reply: str

class SessionResponse(BaseModel):
    session_id: str

@app.post("/session", response_model=SessionResponse)
async def create_session():
    """Create a new chat session and return session ID"""
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "created_at": datetime.now(),
        "messages": []
    }
    logger.debug(f"Created new session: {session_id}")
    return SessionResponse(session_id=session_id)

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage):
    """Process chat message and return response"""
    logger.debug(f"Chat request - Session: {message.session_id}, Text: '{message.text}'")
    
    if message.session_id not in sessions:
        logger.debug(f"Session not found: {message.session_id}")
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Store the message in session
    sessions[message.session_id]["messages"].append({
        "text": message.text,
        "timestamp": datetime.now()
    })
    
    # Simple echo response for now - replace with actual logic later
    reply = f"You said: {message.text}"
    
    logger.debug(f"Chat response - Session: {message.session_id}, Reply: '{reply}'")
    return ChatResponse(reply=reply)

@app.get("/session/{session_id}")
async def get_session(session_id: str):
    """Get session details"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return sessions[session_id]

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
