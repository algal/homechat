#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "httpx",
# ]
# ///

import httpx
import sys
from typing import Optional

BASE_URL = "http://localhost:7000"

def create_session() -> Optional[str]:
    """Create a new session and return session ID"""
    try:
        with httpx.Client() as client:
            response = client.post(f"{BASE_URL}/session")
            response.raise_for_status()
            return response.json()["session_id"]
    except Exception as e:
        print(f"Error creating session: {e}")
        return None

def send_message(session_id: str, text: str) -> Optional[str]:
    """Send message to server and return reply"""
    try:
        with httpx.Client(timeout=60.0) as client:  # 60 second timeout for AI requests
            response = client.post(
                f"{BASE_URL}/chat",
                json={"session_id": session_id, "text": text}
            )
            response.raise_for_status()
            return response.json()["reply"]
    except Exception as e:
        print(f"Error sending message: {e}")
        return None

def main():
    print("Starting chat client...")
    
    # Create session
    session_id = create_session()
    if not session_id:
        print("Failed to create session. Is the server running?")
        sys.exit(1)
    
    print(f"Session created: {session_id}")
    
    # Chat loop
    while True:
        print("\nGo on?")
        user_input = input("> ").strip()
        
        if user_input.lower() in ["that's all", "that is all"]:
            print("Goodbye!")
            break
        
        if not user_input:
            continue
        
        reply = send_message(session_id, user_input)
        if reply:
            print(f"Server: {reply}")
        else:
            print("Failed to get response from server")

if __name__ == "__main__":
    main()
