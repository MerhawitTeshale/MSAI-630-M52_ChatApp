# MSAI-630-M52 ChatApp

A **real-time, AI-powered group chat application** built for the MSAI-630 course.  
Users can join themed chat rooms, exchange messages instantly via WebSockets, and invoke an AI assistant directly in the conversation with `@ai`.

---

## Features

| Category | Details |
|---|---|
| **Real-time messaging** | WebSocket-based broadcast — all users see messages instantly |
| **AI assistant** | Prefix any message with `@ai` to get a reply from OpenAI (GPT-3.5-turbo by default) |
| **Message persistence** | SQLite (swappable for PostgreSQL) via SQLAlchemy async ORM |
| **Multiple rooms** | Create and switch between named rooms; message history per room |
| **User management** | Lightweight username-based identity (no passwords required) |
| **REST API** | Full CRUD-style REST API for rooms, users, and messages |
| **Containerised** | Docker + Docker Compose for one-command deployment |
| **Test suite** | pytest + pytest-asyncio covering API, services, and WebSocket manager |

---

## Architecture

```
┌──────────────┐   HTTP/WebSocket   ┌─────────────────────────────┐
│   Browser    │◄──────────────────►│   FastAPI  (Python 3.11)    │
│  (HTML/JS)   │                    │                             │
└──────────────┘                    │  ┌───────────┐  ┌────────┐  │
                                    │  │  REST API │  │  WS   │  │
                                    │  └─────┬─────┘  └───┬───┘  │
                                    │        │             │      │
                                    │  ┌─────▼─────────────▼───┐  │
                                    │  │   Business logic /    │  │
                                    │  │   ConnectionManager   │  │
                                    │  └───────────┬───────────┘  │
                                    │              │              │
                                    │  ┌───────────▼───────────┐  │
                                    │  │  SQLAlchemy (async)   │  │
                                    │  │  SQLite / PostgreSQL  │  │
                                    │  └───────────────────────┘  │
                                    │                             │
                                    │  ┌───────────────────────┐  │
                                    │  │   OpenAI API client   │  │
                                    │  └───────────────────────┘  │
                                    └─────────────────────────────┘
```

### Directory layout

```
.
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app, startup, static file serving
│   │   ├── config.py        # Settings loaded from environment / .env
│   │   ├── database.py      # Async SQLAlchemy engine & session factory
│   │   ├── models.py        # ORM models: Room, User, Message
│   │   ├── schemas.py       # Pydantic schemas (request/response)
│   │   ├── routers/
│   │   │   ├── rooms.py     # GET/POST /rooms  +  GET/POST /users
│   │   │   └── chat.py      # GET/POST /rooms/{id}/messages  +  WS /ws/{id}/{user}
│   │   └── services/
│   │       ├── ai_service.py    # OpenAI wrapper
│   │       └── chat_service.py  # WebSocket ConnectionManager
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_rooms_users.py
│   │   ├── test_messages.py
│   │   ├── test_ai_service.py
│   │   └── test_chat_service.py
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── index.html
│   └── static/
│       ├── app.js
│       └── styles.css
├── docker-compose.yml
└── README.md
```

---

## Quick Start

### Option A — Docker Compose (recommended)

```bash
# 1. Clone & enter the repo
git clone https://github.com/MerhawitTeshale/MSAI-630-M52_ChatApp.git
cd MSAI-630-M52_ChatApp

# 2. Set your OpenAI key (optional — chat works without it, @ai will be disabled)
export OPENAI_API_KEY=sk-...

# 3. Start
docker compose up --build

# 4. Open http://localhost:8000 in your browser
```

### Option B — Local development

```bash
# Python 3.11+ required
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and set OPENAI_API_KEY if you want the AI assistant

# Run the server (serves frontend too)
uvicorn app.main:app --reload --port 8000
```

Then open **http://localhost:8000**.

---

## Using the Chat

1. **Choose a username** on the login screen and click *Join Chat*.
2. **Select a room** from the sidebar (a *General* room is created automatically).
3. **Type and send** messages — they appear instantly for everyone in the room.
4. **Ask the AI**: prefix your message with `@ai`, for example:
   ```
   @ai What is the difference between supervised and unsupervised learning?
   ```
5. **Create rooms** via the API:
   ```bash
   curl -X POST http://localhost:8000/api/rooms \
        -H "Content-Type: application/json" \
        -d '{"name": "deep-learning", "description": "Neural networks & more"}'
   ```

---

## API Reference

Interactive docs are available at **http://localhost:8000/docs** (Swagger UI).

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`    | `/health`                        | Health check |
| `GET`    | `/api/rooms`                     | List all rooms |
| `POST`   | `/api/rooms`                     | Create a room |
| `GET`    | `/api/rooms/{id}`                | Get room by ID |
| `POST`   | `/api/users`                     | Get or create a user |
| `GET`    | `/api/users/{username}`          | Look up a user |
| `GET`    | `/api/rooms/{id}/messages`       | Paginated message history |
| `POST`   | `/api/rooms/{id}/messages`       | Post a message (REST) |
| `WS`     | `/api/ws/{room_id}/{username}`   | Real-time WebSocket endpoint |

---

## Running Tests

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

Tests use an **in-memory SQLite** database and mock the OpenAI client — no API key required.

---

## Configuration

All settings are read from environment variables (or a `backend/.env` file):

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | *(empty)* | OpenAI API key — enables `@ai` assistant |
| `OPENAI_MODEL` | `gpt-3.5-turbo` | Model to use for AI responses |
| `DATABASE_URL` | `sqlite+aiosqlite:///./chatapp.db` | Async DB connection string |
| `DEBUG` | `false` | Enable verbose logging |
| `CORS_ORIGINS` | `http://localhost:8000` | Allowed CORS origins (comma-separated) |
| `MAX_MESSAGE_LENGTH` | `2000` | Maximum characters per message |
| `MESSAGE_HISTORY_LIMIT` | `100` | Maximum messages returned by history API |

---

## Technical Depth

- **Async throughout**: FastAPI + SQLAlchemy 2.0 async ORM + aiosqlite — no blocking I/O.
- **WebSocket connection manager**: room-scoped broadcast with automatic dead-connection cleanup.
- **AI context window**: last 10 messages are sent as history to OpenAI for contextual responses.
- **Pydantic v2 validation**: strict input validation on all request schemas with custom validators.
- **Dependency injection**: `get_db` session factory is overridden in tests for full isolation.
- **Schema-first API**: OpenAPI/Swagger docs auto-generated from type annotations.
