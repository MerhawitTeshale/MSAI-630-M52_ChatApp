"""Tests for rooms and users REST API."""

import pytest
import pytest_asyncio


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_create_room(client):
    resp = await client.post("/api/rooms", json={"name": "test-room", "description": "A test room"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "test-room"
    assert data["description"] == "A test room"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_duplicate_room(client):
    await client.post("/api/rooms", json={"name": "dup-room"})
    resp = await client.post("/api/rooms", json={"name": "dup-room"})
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_list_rooms(client):
    await client.post("/api/rooms", json={"name": "room-a"})
    await client.post("/api/rooms", json={"name": "room-b"})
    resp = await client.get("/api/rooms")
    assert resp.status_code == 200
    rooms = resp.json()
    names = [r["name"] for r in rooms]
    assert "room-a" in names
    assert "room-b" in names


@pytest.mark.asyncio
async def test_get_room(client):
    create_resp = await client.post("/api/rooms", json={"name": "lookup-room"})
    room_id = create_resp.json()["id"]
    resp = await client.get(f"/api/rooms/{room_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == room_id


@pytest.mark.asyncio
async def test_get_room_not_found(client):
    resp = await client.get("/api/rooms/99999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_user(client):
    resp = await client.post("/api/users", json={"username": "alice"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "alice"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_user_idempotent(client):
    resp1 = await client.post("/api/users", json={"username": "bob"})
    resp2 = await client.post("/api/users", json={"username": "bob"})
    assert resp1.status_code == resp2.status_code == 200
    assert resp1.json()["id"] == resp2.json()["id"]


@pytest.mark.asyncio
async def test_create_user_invalid_username(client):
    resp = await client.post("/api/users", json={"username": "bad user!"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_get_user(client):
    await client.post("/api/users", json={"username": "charlie"})
    resp = await client.get("/api/users/charlie")
    assert resp.status_code == 200
    assert resp.json()["username"] == "charlie"


@pytest.mark.asyncio
async def test_get_user_not_found(client):
    resp = await client.get("/api/users/nobody")
    assert resp.status_code == 404
