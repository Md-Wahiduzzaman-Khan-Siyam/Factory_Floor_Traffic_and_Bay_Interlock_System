from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.junction_manager import JunctionManager
from app.application.telemetry_service import TelemetryIngestionService
from app.domain.engine import JunctionEngine
from app.domain.models import (
    Direction,
    Event,
    EventType,
    Junction,
    VehicleType,
)
from app.infrastructure.db import Base
from app.infrastructure.repositories import AuditRepository


def make_event(
    event_id: str,
    event_type: EventType,
    vehicle_id: str = "vehicle-1",
    sequence_no: int = 1,
) -> Event:
    return Event(
        event_id=event_id,
        junction_id="junction-1",
        vehicle_id=vehicle_id,
        vehicle_type=VehicleType.TRUCK,
        direction=Direction.NORTH,
        event_type=event_type,
        sequence_no=sequence_no,
        timestamp=datetime(2026, 1, 1, 12, 0),
    )


def test_vehicle_arrival_and_clear_keep_queue_nonnegative() -> None:
    junction = Junction(junction_id="junction-1", name="Test")
    engine = JunctionEngine()
    now = datetime(2026, 1, 1, 12, 0)

    engine.handle_event(
        junction, make_event("arrival-1", EventType.VEHICLE_ARRIVED), now
    )
    assert junction.queues[Direction.NORTH] == 1

    engine.handle_event(
        junction,
        make_event("clear-unknown", EventType.VEHICLE_CLEARED, "other-vehicle"),
        now,
    )
    assert junction.queues[Direction.NORTH] == 1

    engine.handle_event(
        junction, make_event("clear-1", EventType.VEHICLE_CLEARED), now
    )
    engine.handle_event(
        junction, make_event("clear-2", EventType.VEHICLE_CLEARED), now
    )
    assert junction.queues[Direction.NORTH] == 0


def test_duplicate_arrival_for_queued_vehicle_does_not_inflate_queue() -> None:
    junction = Junction(junction_id="junction-1", name="Test")
    engine = JunctionEngine()
    now = datetime(2026, 1, 1, 12, 0)
    event = make_event("arrival-1", EventType.VEHICLE_ARRIVED)

    engine.handle_event(junction, event, now)
    engine.handle_event(
        junction, make_event("arrival-2", EventType.VEHICLE_ARRIVED), now
    )

    assert junction.queues[Direction.NORTH] == 1


@pytest.mark.asyncio
async def test_ingestion_deduplicates_and_ignores_out_of_order_sequences() -> None:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    manager = JunctionManager(JunctionEngine(), session_factory)
    await manager.create_junction(Junction(junction_id="junction-1", name="Test"))
    service = TelemetryIngestionService(manager)

    accepted = make_event(
        "event-2", EventType.VEHICLE_ARRIVED, sequence_no=2
    )
    accepted_result = await service.ingest(accepted)
    duplicate_result = await service.ingest(accepted)
    stale = make_event(
        "event-1",
        EventType.VEHICLE_CLEARED,
        sequence_no=1,
    )
    stale_result = await service.ingest(stale)

    assert accepted_result.accepted
    assert duplicate_result.duplicate
    assert stale_result.out_of_order
    assert stale_result.queue_size == 1
    junction = await manager.get_junction("junction-1")
    assert junction.queues[Direction.NORTH] == 1
    with session_factory() as session:
        history = AuditRepository(session).list_for_junction("junction-1")
    assert any(entry.action == "OUT_OF_ORDER_EVENT_IGNORED" for entry in history)

    test_engine.dispose()
