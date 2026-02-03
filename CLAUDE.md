# HomeChatbot Project

## Overview
iOS Shortcut-based voice assistant system for HomePod that proxies conversations through a FastAPI server to AI models with web search capabilities.

## Architecture
- **iOS Shortcut** (HomePod) ↔ **FastAPI Server** ↔ **LiteLLM** ↔ **AI Models with Web Search**
- Session-based conversations with persistent history
- Simple HTTP JSON API optimized for Shortcuts

## Key Files
- `homechat_server.py` - FastAPI server with PEP-723 dependencies
- `homechat_client.py` - Command-line test client
- Both use `uv run` for execution

## API Endpoints
- `POST /session` - Creates new session, returns session_id
- `POST /chat` - Send message with session_id, get AI reply
- `GET /session/{id}` - View session details
- `GET /health` - Health check

## Current Configuration
- Model: `openai/gpt-4o-search-preview` (default; override via `HOMECHAT_MODEL`)
- System prompt: Family assistant for Gallagher household, <50 word responses
- Web search: Medium context size via LiteLLM (only sent for models that support it)

## iOS Shortcut Flow
1. Create session → get session_id (optionally pass `{ "user": "Alexis" }`)
2. Loop: "Go on?" → Ask for Input → Send to /chat → Speak reply
3. Exit on "that's all" (watch for smart apostrophes!)

## Testing Method
```bash
# Start server (non-blocking method)
nohup uv run homechat_server.py > server.log 2>&1 & sleep 2

# Test client
uv run homechat_client.py
```

## Environment Variables
- `OPENAI_API_KEY` - For GPT-4o with web search
- `ANTHROPIC_API_KEY` - For Claude models (if switching back)
- `HOMECHAT_MODEL` - Override model (e.g. `anthropic/claude-3-5-sonnet-20241022`)
- `HOMECHAT_API_TOKEN` - If set, requires `Authorization: Bearer <token>` (all endpoints except `/health`)
- `HOMECHAT_SESSIONS_FILE` - If set, writes session transcripts to disk (debugging; contains prompts + replies)

## Development Notes
- HomePod personal requests route to iPhone for processing
- "Speak Text" action outputs to HomePod speaker
- Web search enables current events, weather, recent news
- Session management handles conversation context automatically
