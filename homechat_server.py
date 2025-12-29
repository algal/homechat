#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "fastapi",
#     "uvicorn[standard]",
#     "litellm"
# ]
# ///

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uuid
from typing import Dict, List
from datetime import datetime
import logging
import json
from pathlib import Path
from litellm import completion

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Home Chat Server", version="1.0.0")

# In-memory session storage
sessions: Dict[str, Dict] = {}

# Save sessions to JSON for debugging
SESSIONS_FILE = Path("sessions.json")

def save_sessions():
    """Save current sessions to JSON file for debugging"""
    try:
        # Convert datetime objects to strings for JSON serialization
        serializable_sessions = {}
        for session_id, session in sessions.items():
            serializable_sessions[session_id] = {
                'created_at': session['created_at'].isoformat(),
                'messages': [
                    {
                        **msg,
                        'timestamp': msg['timestamp'].isoformat()
                    } for msg in session['messages']
                ]
            }
        
        with open(SESSIONS_FILE, 'w') as f:
            json.dump(serializable_sessions, f, indent=2)
        logger.debug(f"Saved {len(sessions)} sessions to {SESSIONS_FILE}")
    except Exception as e:
        logger.error(f"Error saving sessions: {e}")

# Default model - can be overridden via environment variable  
DEFAULT_MODEL = "anthropic/claude-3-5-sonnet-20241022"

# System prompt

from datetime import datetime

requesting_person = "Alexis"
current_date_str = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")

SYSTEM_PROMPT = f"""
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
it as the use, and that information will be provided.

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
    logger.info(f"Created new session: {session_id}")
    return SessionResponse(session_id=session_id)

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage):
    """Process chat message and return response"""
    logger.debug(f"Chat request - Session: {message.session_id}, Text: '{message.text}'")
    
    if message.session_id not in sessions:
        logger.debug(f"Session not found: {message.session_id}")
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Build conversation history for LiteLLM
    conversation_messages = []
    
    # Add system prompt
    conversation_messages.append({"role": "system", "content": SYSTEM_PROMPT})
    
    # Add previous messages from session
    for msg in sessions[message.session_id]["messages"]:
        conversation_messages.append({"role": "user", "content": msg["text"]})
        if "reply" in msg:
            conversation_messages.append({"role": "assistant", "content": msg["reply"]})
    
    # Add current message
    conversation_messages.append({"role": "user", "content": message.text})
    
    try:
        # Call LiteLLM with retry for overloaded errors
        import time
        for attempt in range(3):
            try:
                logger.debug(f"Calling LiteLLM with {len(conversation_messages)} messages (attempt {attempt + 1})")
                response = completion(
                    model=DEFAULT_MODEL,
                    messages=conversation_messages,
                    web_search_options={"search_context_size": "medium"}
                )
                reply = response.choices[0].message.content
                logger.debug(f"LiteLLM response received, length: {len(reply)}")
                break
            except Exception as retry_error:
                if "overloaded" in str(retry_error).lower() and attempt < 2:
                    wait_time = (attempt + 1) * 2  # 2, 4 seconds
                    logger.warning(f"API overloaded, retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise retry_error
        
    except Exception as e:
        logger.error(f"LiteLLM error: {e}")
        reply = f"Sorry, I'm temporarily unavailable. Please try again in a moment."
    
    # Store the message and reply in session
    sessions[message.session_id]["messages"].append({
        "text": message.text,
        "reply": reply,
        "timestamp": datetime.now()
    })
    save_sessions()
    
    logger.debug(f"Chat response - Session: {message.session_id}, Reply: '{reply}'")
    return ChatResponse(reply=reply)

@app.get("/session/{session_id}")
async def get_session(session_id: str):
    """Get session details"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Return session without exposing internal structure
    return {
        "session_id": session_id,
        "created_at": sessions[session_id]["created_at"],
        "message_count": len(sessions[session_id]["messages"])
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
