"""REST endpoints for rooms and users."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Room, User
from app.schemas import RoomCreate, RoomRead, UserCreate, UserRead

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Room endpoints ────────────────────────────────────────────────────────────

@router.get("/rooms", response_model=list[RoomRead])
async def list_rooms(db: AsyncSession = Depends(get_db)):
    """Return all chat rooms."""
    result = await db.execute(select(Room).order_by(Room.created_at))
    return result.scalars().all()


@router.post("/rooms", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_room(payload: RoomCreate, db: AsyncSession = Depends(get_db)):
    """Create a new chat room."""
    existing = await db.execute(select(Room).where(Room.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Room '{payload.name}' already exists",
        )
    room = Room(name=payload.name, description=payload.description)
    db.add(room)
    await db.flush()
    await db.refresh(room)
    return room


@router.get("/rooms/{room_id}", response_model=RoomRead)
async def get_room(room_id: int, db: AsyncSession = Depends(get_db)):
    """Return a single room by ID."""
    room = await db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    return room


# ── User endpoints ────────────────────────────────────────────────────────────

@router.post("/users", response_model=UserRead, status_code=status.HTTP_200_OK)
async def get_or_create_user(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Return existing user or create a new one."""
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if not user:
        user = User(username=payload.username)
        db.add(user)
        await db.flush()
        await db.refresh(user)
    return user


@router.get("/users/{username}", response_model=UserRead)
async def get_user(username: str, db: AsyncSession = Depends(get_db)):
    """Look up a user by username."""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user
