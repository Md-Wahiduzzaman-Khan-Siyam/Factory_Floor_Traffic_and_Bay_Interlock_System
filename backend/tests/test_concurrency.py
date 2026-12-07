import asyncio
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.junction_manager import JunctionManager
from app.domain.engine import JunctionEngine
from app.domain.models import (
    Direction,
    Event,
    EventType,
    Junction,
    Phase,
    VehicleType,
)
from app.domain.state_machine import assert_no_conflicting_greens
from app.infrastructure.db import Base
from app.infrastructure.repositories import (
    AuditRepository,
    JunctionRepository,
    ProcessedEventRepository,
)
from app.application.telemetry_service import TelemetryIngestionService


@pytest.mark.asyncio
async def test_concurrent_events_preserve_queue_and_signal_invariants() -> None:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    manager = JunctionManager(JunctionEngine(), session_factory)
    await manager.create_junction(Junction(junction_id="j-1", name="Test"))
    service = TelemetryIngestionService(manager)
    started_at = datetime(2026, 1, 1, 12, 0)
    directions = tuple(Direction)
    event_count = 80
    events = [
        Event(
            event_id=f"event-{index}",
            junction_id="j-1",
            vehicle_id=f"vehicle-{index}",
            vehicle_type=VehicleType.TRUCK,
            direction=directions[index % len(directions)],
            event_type=EventType.VEHICLE_ARRIVED,
            sequence_no=1,
            timestamp=started_at,
        )
        for index in range(event_count)
    ]

    duplicate_deliveries = [events[0]] * 20
    results = await asyncio.gather(
        *(service.ingest(event) for event in events + duplicate_deliveries)
    )

    assert sum(result.accepted for result in results) == event_count
    assert sum(result.duplicate for result in results) == len(duplicate_deliveries)
    junction = await manager.get_junction("j-1")
    assert sum(junction.queues.values()) == event_count
    assert all(queue_size >= 0 for queue_size in junction.queues.values())
    assert_no_conflicting_greens(junction.desired_signals)
    assert_no_conflicting_greens(junction.actual_signals)
    assert len(junction.last_sequence_no_by_vehicle) == event_count

    with session_factory() as session:
        assert all(
            ProcessedEventRepository(session).contains(event.event_id)
            for event in events
        )
        assert len(AuditRepository(session).list_for_junction("j-1")) == event_count
        persisted = JunctionRepository(session).get("j-1")
        assert persisted is not None
        assert sum(persisted.queues.values()) == event_count

    test_engine.dispose()


@pytest.mark.asyncio
async def test_background_timer_advances_junction_phase() -> None:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    now = datetime(2026, 1, 1, 12, 0)

    def clock() -> datetime:
        nonlocal now
        current = now
        now += timedelta(seconds=2)
        return current

    manager = JunctionManager(
        JunctionEngine(),
        session_factory,
        timer_interval_seconds=0.01,
        clock=clock,
    )
    await manager.create_junction(Junction(junction_id="j-1", name="Test"))
    await manager.start_timers()
    try:
        for _ in range(20):
            junction = await manager.get_junction("j-1")
            if junction.phase is Phase.GREEN:
                break
            await asyncio.sleep(0.01)
        assert junction.phase is Phase.GREEN
    finally:
        await manager.stop_timers()
        test_engine.dispose()
