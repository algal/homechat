# HomeChat

Tiny FastAPI chat server intended to be easy to call from an iOS Shortcut (e.g., via HomePod).

## Run

Requires Python 3.11+ and `uv`.

```bash
uv run homechat_server.py
```

Server listens on `0.0.0.0:7000` by default.

## Endpoints

- `POST /session` → `{ "session_id": "..." }`
- `POST /chat` with `{ "session_id": "...", "text": "..." }` → `{ "reply": "..." }`
- `GET /session/{session_id}` → basic session metadata
- `GET /health` → `{ "status": "healthy" }`

## iOS Shortcut sketch

1. `POST /session` (optionally include a user name; see below) → store `session_id`
2. Loop:
   - Ask for Input → `text`
   - `POST /chat` with `session_id` + `text`
   - Speak Text with `reply`

## Configuration (env vars)

- `HOMECHAT_MODEL` (default: `openai/gpt-4o-search-preview`)
- `HOMECHAT_WEB_SEARCH_CONTEXT_SIZE` (default: `medium`; only sent when the model supports web search)
- `HOMECHAT_BIND_HOST` (default: `0.0.0.0`)
- `HOMECHAT_PORT` (default: `7000`)
- `HOMECHAT_LOG_LEVEL` (default: `INFO`)
- `HOMECHAT_MAX_TURNS` (default: `20`) – caps stored history per session
- `HOMECHAT_MAX_TEXT_CHARS` (default: `2000`) – caps input length

### Optional: per-session user name

`POST /session` accepts an optional JSON body:

```json
{ "user": "Alexis" }
```

### Optional: simple auth token

If you set `HOMECHAT_API_TOKEN`, the server requires `Authorization: Bearer <token>` on all endpoints except `/health`.

### Optional: persist sessions to disk (debugging)

If you set `HOMECHAT_SESSIONS_FILE`, the server writes session transcripts to that path (contains user prompts + model replies).

