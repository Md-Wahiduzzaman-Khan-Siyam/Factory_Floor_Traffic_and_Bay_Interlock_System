"""Per-junction transaction serialization and non-blocking phase timers."""

import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TypeVar

from sqlalchemy.orm import Session

from app.domain.engine import JunctionEngine
from app.domain.models import AuditEntry, Junction
from app.infrastructure.repositories import AuditRepository, JunctionRepository

T = TypeVar("T")
SessionFactory = Callable[[], Session]
JunctionOperation = Callable[[Junction, Session], T]


class JunctionNotFound(LookupError):
    pass


class JunctionAlreadyExists(ValueError):
    pass


class JunctionManager:
    def __init__(
        self,
        engine: JunctionEngine,
        session_factory: SessionFactory,
        timer_interval_seconds: float = 0.25,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if timer_interval_seconds <= 0:
            raise ValueError("timer_interval_seconds must be positive")
        self.engine = engine
        self._session_factory = session_factory
        self._timer_interval_seconds = timer_interval_seconds
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._locks: dict[str, asyncio.Lock] = {}
        self._timer_task: asyncio.Task[None] | None = None

    def now(self) -> datetime:
        return self._clock()

    async def run(self, junction_id: str, operation: JunctionOperation[T]) -> T:
        async with self._lock_for(junction_id):
            with self._session_factory() as session:
                repository = JunctionRepository(session)
                junction = repository.get(junction_id)
                if junction is None:
                    raise JunctionNotFound(junction_id)
                result = operation(junction, session)
                repository.save(junction)
                session.commit()
                return result

    async def create_junction(self, junction: Junction) -> Junction:
        async with self._lock_for(junction.junction_id):
            with self._session_factory() as session:
                repository = JunctionRepository(session)
                if repository.get(junction.junction_id) is not None:
                    raise JunctionAlreadyExists(junction.junction_id)
                repository.save(junction)
                session.commit()
                return junction

    async def get_junction(self, junction_id: str) -> Junction:
        async with self._lock_for(junction_id):
            with self._session_factory() as session:
                junction = JunctionRepository(session).get(junction_id)
                if junction is None:
                    raise JunctionNotFound(junction_id)
                return junction

    async def list_junctions(self) -> list[Junction]:
        with self._session_factory() as session:
            return JunctionRepository(session).list_all()

    async def get_history(
        self,
        junction_id: str,
        action: str | None = None,
        direction: str | None = None,
        mode: str | None = None,
    ) -> list[AuditEntry]:
        async with self._lock_for(junction_id):
            with self._session_factory() as session:
                if JunctionRepository(session).get(junction_id) is None:
                    raise JunctionNotFound(junction_id)
                return AuditRepository(session).list_for_junction(
                    junction_id,
                    action=action,
                    direction=direction,
                    mode=mode,
                )

    async def start_timers(self) -> None:
        if self._timer_task is None or self._timer_task.done():
            self._timer_task = asyncio.create_task(self._timer_loop())

    async def stop_timers(self) -> None:
        if self._timer_task is None:
            return
        self._timer_task.cancel()
        try:
            await self._timer_task
        except asyncio.CancelledError:
            pass
        finally:
            self._timer_task = None

    async def _timer_loop(self) -> None:
        while True:
            for junction_id in self._junction_ids():
                await self.run(junction_id, self._tick_transaction)
            await asyncio.sleep(self._timer_interval_seconds)

    def _junction_ids(self) -> list[str]:
        with self._session_factory() as session:
            return [
                junction.junction_id
                for junction in JunctionRepository(session).list_all()
            ]

    def _tick_transaction(
        self, junction: Junction, session: Session
    ) -> list[AuditEntry]:
        entries = self.engine.tick(junction, self.now())
        AuditRepository(session).append_many(entries)
        return entries

    def _lock_for(self, junction_id: str) -> asyncio.Lock:
        if junction_id not in self._locks:
            self._locks[junction_id] = asyncio.Lock()
        return self._locks[junction_id]
