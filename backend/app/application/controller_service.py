"""Controller acknowledgment simulation."""

import asyncio
from dataclasses import dataclass
from typing import Protocol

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

CONTROLLER_ACK_TIMEOUT_SECONDS = 1.0


class ControllerAdapter(Protocol):
    async def send_command(
        self,
        junction_id: str,
        desired_signals: dict[Direction, SignalState],
        status: ControllerAckStatus,
        delay_ms: int = 0,
    ) -> ControllerAck: ...


@dataclass(frozen=True)
class ControllerResult:
    status: ControllerAckStatus
    mode: Mode


class ControllerService:
    def __init__(
        self,
        manager: JunctionManager,
        adapter: ControllerAdapter,
        timeout_seconds: float = CONTROLLER_ACK_TIMEOUT_SECONDS,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self._manager = manager
        self._adapter = adapter
        self._timeout_seconds = timeout_seconds

    async def simulate_ack(
        self,
        junction_id: str,
        status: ControllerAckStatus,
        delay_ms: int = 0,
    ) -> ControllerResult:
        if delay_ms < 0:
            raise ValueError("delay_ms must be non-negative")

        desired_signals = await self._manager.run(
            junction_id,
            lambda junction, _session: dict(junction.desired_signals),
        )
        try:
            ack = await asyncio.wait_for(
                self._adapter.send_command(
                    junction_id,
                    desired_signals,
                    status,
                    delay_ms=delay_ms,
                ),
                timeout=self._timeout_seconds,
            )
        except TimeoutError:
            ack = ControllerAck(
                junction_id=junction_id,
                status=ControllerAckStatus.TIMEOUT,
            )

        def apply_ack(junction: Junction, session: Session) -> ControllerResult:
            now = self._manager.now()
            audit_entries = self._manager.engine.handle_ack(junction, ack, now)
            AuditRepository(session).append_many(audit_entries)
            return ControllerResult(status=ack.status, mode=junction.mode)

        return await self._manager.run(junction_id, apply_ack)
