"""WebSocket and REST endpoints for chat messages."""

import json
import logging
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db, AsyncSessionLocal
from app.models import Message, Room, User
from app.schemas import MessageCreate, MessageRead, WSMessageIn
from app.services.ai_service import ai_service
from app.services.chat_service import manager

logger = logging.getLogger(__name__)
router = APIRouter()

AI_TRIGGER = "@ai"


# ── Helper ────────────────────────────────────────────────────────────────────

async def _get_or_create_user(db: AsyncSession, username: str) -> User:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user:
        user = User(username=username)
        db.add(user)
        await db.flush()
        await db.refresh(user)
    return user


async def _save_message(
    db: AsyncSession,
    room_id: int,
    content: str,
    sender: str,
    is_ai: bool = False,
    user_id: int | None = None,
) -> Message:
    msg = Message(
        content=content,
        sender=sender,
        is_ai=is_ai,
        room_id=room_id,
        user_id=user_id,
    )
    db.add(msg)
    await db.flush()
    await db.refresh(msg)
    return msg


# ── REST message history ──────────────────────────────────────────────────────

@router.get("/rooms/{room_id}/messages", response_model=list[MessageRead])
async def get_messages(
    room_id: int,
    limit: int = Query(default=50, le=settings.MESSAGE_HISTORY_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Return paginated message history for a room."""
    room = await db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    result = await db.execute(
        select(Message)
        .where(Message.room_id == room_id)
        .order_by(Message.created_at)
        .limit(limit)
        .offset(offset)
    )
    return result.scalars().all()


@router.post(
    "/rooms/{room_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_message(
    room_id: int, payload: MessageCreate, db: AsyncSession = Depends(get_db)
):
    """Send a message via REST (primarily for testing/integration)."""
    room = await db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    user = await _get_or_create_user(db, payload.sender)
    if len(payload.content) > settings.MAX_MESSAGE_LENGTH:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Message too long")
    msg = await _save_message(db, room_id, payload.content, payload.sender, user_id=user.id)
    return msg


# ── WebSocket ─────────────────────────────────────────────────────────────────

@router.websocket("/ws/{room_id}/{username}")
async def websocket_endpoint(room_id: int, username: str, websocket: WebSocket):
    """Real-time WebSocket endpoint for a chat room."""
    # Validate room and user using a fresh session
    async with AsyncSessionLocal() as db:
        room = await db.get(Room, room_id)
        if not room:
            await websocket.close(code=4004, reason="Room not found")
            return
        user = await _get_or_create_user(db, username)
        user_id = user.id
        await db.commit()

    await manager.connect(room_id, username, websocket)

    # Announce join
    await manager.broadcast(
        room_id,
        {"event": "join", "sender": username, "content": f"{username} joined the room", "is_ai": False},
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                msg_in = WSMessageIn(**data)
            except Exception:
                await manager.send_personal(
                    websocket, {"event": "error", "sender": "system", "content": "Invalid message format", "is_ai": False}
                )
                continue

            content = msg_in.content.strip()
            if not content:
                continue

            # Persist and broadcast the user message
            async with AsyncSessionLocal() as db:
                saved = await _save_message(db, room_id, content, username, user_id=user_id)
                msg_ts = saved.created_at.replace(tzinfo=timezone.utc).isoformat()
                msg_id = saved.id
                await db.commit()

            await manager.broadcast(
                room_id,
                {
                    "event": "message",
                    "sender": username,
                    "content": content,
                    "is_ai": False,
                    "message_id": msg_id,
                    "created_at": msg_ts,
                },
            )

            # If message starts with @ai, get an AI response
            if content.lower().startswith(AI_TRIGGER) and ai_service.is_configured():
                ai_prompt = content.removeprefix(AI_TRIGGER).strip()
                if not ai_prompt:
                    ai_prompt = content
                try:
                    # Retrieve recent history for context
                    async with AsyncSessionLocal() as db:
                        result = await db.execute(
                            select(Message)
                            .where(Message.room_id == room_id)
                            .order_by(Message.created_at.desc())
                            .limit(10)
                        )
                        recent = list(reversed(result.scalars().all()))

                    history = [
                        {"role": "assistant" if m.is_ai else "user", "content": m.content}
                        for m in recent[:-1]  # exclude the message we just saved
                    ]

                    ai_reply = await ai_service.get_response(ai_prompt, history)

                    async with AsyncSessionLocal() as db:
                        ai_msg = await _save_message(db, room_id, ai_reply, "AI Assistant", is_ai=True)
                        ai_ts = ai_msg.created_at.replace(tzinfo=timezone.utc).isoformat()
                        ai_id = ai_msg.id
                        await db.commit()

                    await manager.broadcast(
                        room_id,
                        {
                            "event": "ai_response",
                            "sender": "AI Assistant",
                            "content": ai_reply,
                            "is_ai": True,
                            "message_id": ai_id,
                            "created_at": ai_ts,
                        },
                    )
                except Exception as exc:
                    logger.error("AI response error: %s", exc)
                    await manager.send_personal(
                        websocket,
                        {
                            "event": "error",
                            "sender": "system",
                            "content": "AI assistant is unavailable. Please check your OPENAI_API_KEY.",
                            "is_ai": False,
                        },
                    )

    except WebSocketDisconnect:
        manager.disconnect(room_id, username, websocket)
        await manager.broadcast(
            room_id,
            {"event": "leave", "sender": username, "content": f"{username} left the room", "is_ai": False},
        )
