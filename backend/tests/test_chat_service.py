"""Tests for the WebSocket connection manager."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.chat_service import ConnectionManager


@pytest.mark.asyncio
async def test_connect_and_active_users():
    mgr = ConnectionManager()
    ws = AsyncMock()
    await mgr.connect(1, "alice", ws)
    ws.accept.assert_called_once()
    assert "alice" in mgr.active_users(1)


@pytest.mark.asyncio
async def test_disconnect_removes_user():
    mgr = ConnectionManager()
    ws = AsyncMock()
    await mgr.connect(1, "bob", ws)
    mgr.disconnect(1, "bob", ws)
    assert "bob" not in mgr.active_users(1)


@pytest.mark.asyncio
async def test_broadcast_sends_to_all():
    mgr = ConnectionManager()
    ws1, ws2 = AsyncMock(), AsyncMock()
    await mgr.connect(1, "u1", ws1)
    await mgr.connect(1, "u2", ws2)

    payload = {"event": "message", "sender": "u1", "content": "hi", "is_ai": False}
    await mgr.broadcast(1, payload)

    ws1.send_json.assert_called_once_with(payload)
    ws2.send_json.assert_called_once_with(payload)


@pytest.mark.asyncio
async def test_broadcast_skips_empty_room():
    mgr = ConnectionManager()
    # Should not raise even if no connections
    await mgr.broadcast(999, {"event": "message", "sender": "x", "content": "y", "is_ai": False})


@pytest.mark.asyncio
async def test_broadcast_removes_dead_connections():
    mgr = ConnectionManager()
    ws_ok = AsyncMock()
    ws_dead = AsyncMock()
    ws_dead.send_json.side_effect = Exception("connection closed")

    await mgr.connect(1, "live", ws_ok)
    await mgr.connect(1, "dead", ws_dead)

    await mgr.broadcast(1, {"event": "message", "sender": "x", "content": "y", "is_ai": False})

    # dead connection should have been removed
    assert "dead" not in mgr.active_users(1)
    assert "live" in mgr.active_users(1)


@pytest.mark.asyncio
async def test_active_users_empty_room():
    mgr = ConnectionManager()
    assert mgr.active_users(42) == []


@pytest.mark.asyncio
async def test_send_personal():
    mgr = ConnectionManager()
    ws = AsyncMock()
    payload = {"event": "error", "sender": "system", "content": "bad", "is_ai": False}
    await mgr.send_personal(ws, payload)
    ws.send_json.assert_called_once_with(payload)
