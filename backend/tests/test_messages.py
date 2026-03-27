"""Tests for the chat messages REST API."""

import pytest


@pytest.mark.asyncio
async def test_post_and_get_messages(client):
    # Create a room and post a message
    room_resp = await client.post("/api/rooms", json={"name": "msg-room"})
    room_id = room_resp.json()["id"]

    msg_resp = await client.post(
        f"/api/rooms/{room_id}/messages",
        json={"content": "Hello world", "sender": "dave"},
    )
    assert msg_resp.status_code == 201
    msg = msg_resp.json()
    assert msg["content"] == "Hello world"
    assert msg["sender"] == "dave"
    assert msg["is_ai"] is False
    assert msg["room_id"] == room_id

    # Retrieve messages
    history_resp = await client.get(f"/api/rooms/{room_id}/messages")
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history) >= 1
    assert history[-1]["content"] == "Hello world"


@pytest.mark.asyncio
async def test_post_message_room_not_found(client):
    resp = await client.post(
        "/api/rooms/99999/messages",
        json={"content": "test", "sender": "eve"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_messages_empty_room(client):
    room_resp = await client.post("/api/rooms", json={"name": "empty-room"})
    room_id = room_resp.json()["id"]
    resp = await client.get(f"/api/rooms/{room_id}/messages")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_message_pagination(client):
    room_resp = await client.post("/api/rooms", json={"name": "paged-room"})
    room_id = room_resp.json()["id"]

    for i in range(5):
        await client.post(
            f"/api/rooms/{room_id}/messages",
            json={"content": f"msg {i}", "sender": "frank"},
        )

    resp = await client.get(f"/api/rooms/{room_id}/messages?limit=2&offset=0")
    assert resp.status_code == 200
    assert len(resp.json()) == 2

    resp2 = await client.get(f"/api/rooms/{room_id}/messages?limit=2&offset=2")
    assert resp2.status_code == 200
    assert len(resp2.json()) == 2


@pytest.mark.asyncio
async def test_multiple_senders_in_room(client):
    room_resp = await client.post("/api/rooms", json={"name": "multi-sender-room"})
    room_id = room_resp.json()["id"]

    await client.post(f"/api/rooms/{room_id}/messages", json={"content": "hi", "sender": "userA"})
    await client.post(f"/api/rooms/{room_id}/messages", json={"content": "hey", "sender": "userB"})

    history = (await client.get(f"/api/rooms/{room_id}/messages")).json()
    senders = {m["sender"] for m in history}
    assert "userA" in senders
    assert "userB" in senders
