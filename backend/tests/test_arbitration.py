from datetime import datetime, timedelta

import pytest

from app.domain.engine import CommandRejected, JunctionEngine, MANUAL_OVERRIDE_SECONDS
from app.domain.models import (
    Command,
    CommandType,
    Direction,
    Event,
    EventType,
    Junction,
    Mode,
    Phase,
    SignalState,
    VehicleType,
)


def manual_command(
    command_id: str, direction: Direction, now: datetime
) -> Command:
    return Command(
        command_id=command_id,
        junction_id="junction-1",
        command_type=CommandType.MANUAL_GREEN_REQUEST,
        requested_at=now,
        direction=direction,
    )


def test_conflicting_manual_direction_is_rejected() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    engine = JunctionEngine()
    engine.handle_command(junction, manual_command("cmd-1", Direction.NORTH, now), now)

    with pytest.raises(CommandRejected, match="conflicting"):
        engine.handle_command(
            junction, manual_command("cmd-2", Direction.EAST, now), now
        )

    assert junction.mode is Mode.MANUAL
    assert junction.manual_direction is Direction.NORTH


def test_manual_override_expires_back_to_automatic() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    engine = JunctionEngine()
    engine.handle_command(junction, manual_command("cmd-1", Direction.NORTH, now), now)

    audit = engine.tick(
        junction, now + timedelta(seconds=MANUAL_OVERRIDE_SECONDS)
    )

    assert junction.mode is Mode.AUTOMATIC
    assert junction.manual_expires_at is None
    assert any(entry.action == "MANUAL_OVERRIDE_EXPIRED" for entry in audit)


def test_repeating_same_manual_request_renews_expiry() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    engine = JunctionEngine()
    engine.handle_command(junction, manual_command("cmd-1", Direction.NORTH, now), now)
    renewed_at = now + timedelta(seconds=30)

    engine.handle_command(
        junction, manual_command("cmd-2", Direction.NORTH, renewed_at), renewed_at
    )

    assert junction.manual_expires_at == renewed_at + timedelta(
        seconds=MANUAL_OVERRIDE_SECONDS
    )


def test_emergency_preempts_manual_through_clearance_sequence() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    junction.desired_signals = {
        direction: (
            SignalState.GREEN
            if direction in (Direction.NORTH, Direction.SOUTH)
            else SignalState.RED
        )
        for direction in Direction
    }
    junction.phase = Phase.GREEN
    junction.mode = Mode.MANUAL
    junction.manual_direction = Direction.NORTH
    junction.manual_expires_at = now + timedelta(seconds=MANUAL_OVERRIDE_SECONDS)
    engine = JunctionEngine()
    emergency = Event(
        event_id="emergency-1",
        junction_id="junction-1",
        vehicle_id="ambulance-1",
        vehicle_type=VehicleType.EMERGENCY,
        direction=Direction.EAST,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=1,
        timestamp=now,
    )

    engine.handle_event(junction, emergency, now)
    assert junction.mode is Mode.EMERGENCY
    assert junction.manual_expires_at is None
    assert junction.phase is Phase.YELLOW

    engine.tick(junction, now + timedelta(seconds=5))
    assert junction.phase is Phase.ALL_RED
    engine.tick(junction, now + timedelta(seconds=7))

    assert junction.phase is Phase.GREEN
    assert junction.desired_signals[Direction.EAST] is SignalState.GREEN
    assert junction.desired_signals[Direction.WEST] is SignalState.RED
    assert junction.mode is Mode.EMERGENCY
