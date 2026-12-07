"""Deterministic scoring for the north/south and east/west phases."""

from collections.abc import Iterable
from datetime import datetime

from app.domain.models import Direction, Junction

Axis = tuple[Direction, ...]

NORTH_SOUTH_AXIS: Axis = (Direction.NORTH, Direction.SOUTH)
EAST_WEST_AXIS: Axis = (Direction.EAST, Direction.WEST)

QUEUE_SIZE_WEIGHT = 1.0
VEHICLE_PRIORITY_WEIGHT = 5.0
WAIT_TIME_WEIGHT = 0.1
STARVATION_THRESHOLD_SECONDS = 30
STARVATION_BONUS = 100.0


def _normalize_axis(axis: Direction | Iterable[Direction]) -> Axis:
    directions = (
        (axis,)
        if isinstance(axis, Direction)
        else tuple(dict.fromkeys(axis))
    )
    if not directions:
        raise ValueError("An axis must contain at least one direction")
    if any(not isinstance(direction, Direction) for direction in directions):
        raise ValueError("Axis contains an unknown direction")
    north_south = {Direction.NORTH, Direction.SOUTH}
    east_west = {Direction.EAST, Direction.WEST}
    if set(directions) & north_south and set(directions) & east_west:
        raise ValueError("An axis cannot contain conflicting directions")
    return directions


def score_phase(
    junction: Junction,
    axis: Direction | Iterable[Direction],
    now: datetime,
) -> float:
    """Score an axis by demand, highest queued priority, wait, and starvation."""
    directions = _normalize_axis(axis)
    queue_size = sum(
        max(0, junction.queues.get(direction, 0)) for direction in directions
    )
    priorities = (
        int(vehicle_type)
        for direction in directions
        if junction.queues.get(direction, 0) > 0
        for vehicle_type in junction.queued_vehicles.get(direction, {}).values()
    )
    vehicle_priority = max(priorities, default=0)
    wait_seconds = max(
        (
            max(0.0, (now - started_at).total_seconds())
            for direction in directions
            if junction.queues.get(direction, 0) > 0
            and (started_at := junction.queue_wait_started_at.get(direction))
            is not None
        ),
        default=0.0,
    )
    starvation_bonus = (
        STARVATION_BONUS
        if queue_size > 0 and wait_seconds >= STARVATION_THRESHOLD_SECONDS
        else 0.0
    )

    return (
        queue_size * QUEUE_SIZE_WEIGHT
        + vehicle_priority * VEHICLE_PRIORITY_WEIGHT
        + wait_seconds * WAIT_TIME_WEIGHT
        + starvation_bonus
    )


def choose_next_axis(junction: Junction, now: datetime) -> Axis:
    """Choose the highest-scoring axis; ties resolve north/south first."""
    axes = (NORTH_SOUTH_AXIS, EAST_WEST_AXIS)
    return max(axes, key=lambda axis: score_phase(junction, axis, now))
