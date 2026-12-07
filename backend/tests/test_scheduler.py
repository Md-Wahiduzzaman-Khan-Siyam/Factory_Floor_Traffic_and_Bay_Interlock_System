from datetime import datetime, timedelta

from app.domain.models import Direction, Junction, VehicleType
from app.domain.scheduler import (
    EAST_WEST_AXIS,
    NORTH_SOUTH_AXIS,
    STARVATION_BONUS,
    VEHICLE_PRIORITY_WEIGHT,
    WAIT_TIME_WEIGHT,
    QUEUE_SIZE_WEIGHT,
    choose_next_axis,
    score_phase,
)


def test_score_includes_queue_priority_wait_and_starvation() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    junction.queues[Direction.NORTH] = 2
    junction.queue_wait_started_at[Direction.NORTH] = now - timedelta(seconds=30)
    junction.queued_vehicles[Direction.NORTH]["truck-1"] = VehicleType.TRUCK

    score = score_phase(junction, NORTH_SOUTH_AXIS, now)

    expected = (
        2 * QUEUE_SIZE_WEIGHT
        + int(VehicleType.TRUCK) * VEHICLE_PRIORITY_WEIGHT
        + 30 * WAIT_TIME_WEIGHT
        + STARVATION_BONUS
    )
    assert score == expected


def test_scheduler_selects_higher_scoring_axis() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    junction = Junction(junction_id="junction-1", name="Test")
    junction.queues[Direction.EAST] = 1
    junction.queue_wait_started_at[Direction.EAST] = now
    junction.queued_vehicles[Direction.EAST]["emergency-1"] = VehicleType.EMERGENCY

    assert choose_next_axis(junction, now) == EAST_WEST_AXIS
