from datetime import datetime

from app.domain.engine import JunctionEngine
from app.domain.models import (
    Direction,
    Event,
    EventType,
    Junction,
    VehicleType,
)


def make_event(
    event_id: str,
    event_type: EventType,
    vehicle_id: str = "vehicle-1",
) -> Event:
    return Event(
        event_id=event_id,
        junction_id="junction-1",
        vehicle_id=vehicle_id,
        vehicle_type=VehicleType.TRUCK,
        direction=Direction.NORTH,
        event_type=event_type,
        sequence_no=1,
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
