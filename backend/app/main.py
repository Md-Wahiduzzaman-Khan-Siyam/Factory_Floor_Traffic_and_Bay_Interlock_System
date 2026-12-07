"""App wiring: create app, CORS, routers, startup (init DB, crash recovery, start timers)."""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import telemetry, junctions, controller
from app.application.junction_manager import JunctionManager
from app.domain.engine import JunctionEngine
from app.infrastructure.db import SessionLocal, init_db
from app.infrastructure.repositories import recover_interrupted_transitions


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    with SessionLocal() as session:
        recover_interrupted_transitions(session, datetime.now(timezone.utc))
    manager = JunctionManager(JunctionEngine(), SessionLocal)
    application.state.junction_manager = manager
    await manager.start_timers()
    yield
    await manager.stop_timers()


app = FastAPI(
    title="Factory Floor Traffic & Bay Interlock",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(telemetry.router)
app.include_router(junctions.router)
app.include_router(controller.router)
