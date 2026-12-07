"""Asynchronous simulated PLC used by the controller application service."""

import asyncio

from app.domain.models import (
    ControllerAck,
    ControllerAckStatus,
    Direction,
    SignalState,
)


class SimulatedController:
    async def send_command(
        self,
        junction_id: str,
        desired_signals: dict[Direction, SignalState],
        status: ControllerAckStatus,
        delay_ms: int = 0,
    ) -> ControllerAck:
        if delay_ms < 0:
            raise ValueError("delay_ms must be non-negative")
        if status is ControllerAckStatus.TIMEOUT:
            raise ValueError(
                "TIMEOUT is produced by the adapter timeout, not requested"
            )

        if status is not ControllerAckStatus.OFFLINE and delay_ms:
            await asyncio.sleep(delay_ms / 1000)

        acknowledged_signals = (
            dict(desired_signals) if status is ControllerAckStatus.ACK else None
        )
        return ControllerAck(
            junction_id=junction_id,
            status=status,
            acknowledged_signals=acknowledged_signals,
        )
