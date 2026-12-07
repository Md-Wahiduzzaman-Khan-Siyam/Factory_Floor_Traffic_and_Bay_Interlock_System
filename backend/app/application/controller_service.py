"""Controller acknowledgment simulation."""

import asyncio
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.application.junction_manager import JunctionManager
from app.domain.models import (
    ControllerAck,
    ControllerAckStatus,
    Direction,
    Junction,
    Mode,
    SignalState,
)
from app.infrastructure.repositories import AuditRepository


@dataclass(frozen=True)
class ControllerResult:
    status: ControllerAckStatus
    mode: Mode


class ControllerService:
    def __init__(self, manager: JunctionManager) -> None:
        self._manager = manager

    async def simulate_ack(
        self,
        junction_id: str,
        status: ControllerAckStatus,
        delay_ms: int = 0,
    ) -> ControllerResult:
        if delay_ms < 0:
            raise ValueError("delay_ms must be non-negative")

        acknowledged_signals: dict[Direction, SignalState] | None = None
        if delay_ms:
            acknowledged_signals = await self._manager.run(
                junction_id,
                lambda junction, _session: dict(junction.desired_signals),
            )
            await asyncio.sleep(delay_ms / 1000)

        def apply_ack(junction: Junction, session: Session) -> ControllerResult:
            now = self._manager.now()
            ack = ControllerAck(
                junction_id=junction_id,
                status=status,
                acknowledged_signals=acknowledged_signals,
            )
            audit_entries = self._manager.engine.handle_ack(junction, ack, now)
            AuditRepository(session).append_many(audit_entries)
            return ControllerResult(status=status, mode=junction.mode)

        return await self._manager.run(junction_id, apply_ack)
