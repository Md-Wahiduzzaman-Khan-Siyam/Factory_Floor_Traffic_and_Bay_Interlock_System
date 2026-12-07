from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.controller_service import ControllerService
from app.application.junction_manager import JunctionManager
from app.domain.engine import JunctionEngine
from app.domain.models import (
    ControllerAckStatus,
    Direction,
    Junction,
    Mode,
    Phase,
    SignalState,
)
from app.infrastructure.controller_adapter import SimulatedController
from app.infrastructure.db import Base


def build_manager() -> tuple[JunctionManager, object]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    manager = JunctionManager(JunctionEngine(), session_factory)
    return manager, test_engine


def signals(north: SignalState) -> dict[Direction, SignalState]:
    return {
        Direction.NORTH: north,
        Direction.SOUTH: SignalState.RED,
        Direction.EAST: SignalState.RED,
        Direction.WEST: SignalState.RED,
    }


def all_red_signals() -> dict[Direction, SignalState]:
    return {direction: SignalState.ALL_RED for direction in Direction}


async def create_junction(manager: JunctionManager) -> None:
    await manager.create_junction(
        Junction(
            junction_id="j-1",
            name="Test",
            desired_signals=signals(SignalState.GREEN),
            actual_signals=signals(SignalState.YELLOW),
            phase=Phase.GREEN,
            phase_started_at=datetime(2026, 1, 1),
        )
    )


@pytest.mark.asyncio
async def test_ack_updates_actual_signals_only_after_acknowledgment() -> None:
    manager, test_engine = build_manager()
    try:
        await create_junction(manager)
        service = ControllerService(manager, SimulatedController())

        result = await service.simulate_ack("j-1", ControllerAckStatus.ACK)
        junction = await manager.get_junction("j-1")

        assert result.mode is Mode.AUTOMATIC
        assert junction.desired_signals == signals(SignalState.GREEN)
        assert junction.actual_signals == signals(SignalState.GREEN)
    finally:
        test_engine.dispose()


@pytest.mark.asyncio
async def test_nack_degrades_without_claiming_requested_signals_are_actual() -> None:
    manager, test_engine = build_manager()
    try:
        await create_junction(manager)
        service = ControllerService(manager, SimulatedController())

        result = await service.simulate_ack("j-1", ControllerAckStatus.NACK)
        junction = await manager.get_junction("j-1")

        assert result.mode is Mode.DEGRADED
        assert junction.desired_signals == signals(SignalState.GREEN)
        assert junction.actual_signals == signals(SignalState.YELLOW)
    finally:
        test_engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "delay_ms"),
    [
        (ControllerAckStatus.OFFLINE, 0),
        (ControllerAckStatus.ACK, 100),
    ],
)
async def test_offline_or_timeout_enters_fail_safe_without_faking_actual_state(
    status: ControllerAckStatus,
    delay_ms: int,
) -> None:
    manager, test_engine = build_manager()
    try:
        await create_junction(manager)
        service = ControllerService(
            manager,
            SimulatedController(),
            timeout_seconds=0.01,
        )

        result = await service.simulate_ack("j-1", status, delay_ms=delay_ms)
        junction = await manager.get_junction("j-1")

        assert result.mode is Mode.FAIL_SAFE
        assert junction.desired_signals == all_red_signals()
        assert junction.actual_signals == signals(SignalState.YELLOW)
        assert junction.phase is Phase.ALL_RED
    finally:
        test_engine.dispose()
