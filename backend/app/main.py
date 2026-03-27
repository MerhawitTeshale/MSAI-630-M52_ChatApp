"""FastAPI application entry point."""

import logging
import pathlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import chat, rooms

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):  # noqa: ARG001
    logger.info("Initialising database …")
    await init_db()
    logger.info("Database ready.")

    # Ensure a default room exists
    from app.database import AsyncSessionLocal  # noqa: PLC0415
    from app.models import Room  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Room).where(Room.name == "General"))
        if not result.scalar_one_or_none():
            db.add(Room(name="General", description="The default chat room"))
            await db.commit()
            logger.info("Created default 'General' room.")

    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Real-time AI-powered chat application for MSAI-630.",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(rooms.router, prefix="/api", tags=["rooms-users"])
app.include_router(chat.router, prefix="/api", tags=["messages"])

# Serve the frontend
_frontend_dir = pathlib.Path(__file__).parent.parent.parent / "frontend"
if _frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_frontend_dir / "static")), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_frontend():
        return FileResponse(str(_frontend_dir / "index.html"))


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "version": settings.APP_VERSION}
