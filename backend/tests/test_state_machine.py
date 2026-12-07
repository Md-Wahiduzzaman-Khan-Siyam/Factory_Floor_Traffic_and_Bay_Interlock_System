from datetime import datetime, timedelta

import pytest

from app.domain.models import Direction, Junction, Phase, SignalState
from app.domain.state_machine import (
    SafetyViolation,
    advance_phase,
    assert_no_conflicting_greens,
    assert_valid_transition,
    start_transition,
)


def green_signals(*directions: Direction) -> dict[Direction, SignalState]:
    return {
        direction: (
            SignalState.GREEN if direction in directions else SignalState.RED
        )
        for direction in Direction
    }


def green_junction() -> Junction:
    junction = Junction(junction_id="j-1", name="Test junction")
    junction.desired_signals = green_signals(Direction.NORTH, Direction.SOUTH)
    junction.phase = Phase.GREEN
    return junction


def test_conflicting_greens_are_rejected() -> None:
    signals = green_signals(Direction.NORTH, Direction.EAST)

    with pytest.raises(SafetyViolation, match="conflict"):
        assert_no_conflicting_greens(signals)


def test_direct_green_to_green_transition_is_rejected() -> None:
    previous = green_signals(Direction.NORTH, Direction.SOUTH)
    current = green_signals(Direction.EAST, Direction.WEST)

    with pytest.raises(SafetyViolation, match="separated"):
        assert_valid_transition(previous, current)


def test_yellow_phase_lasts_at_least_five_seconds() -> None:
    started_at = datetime(2026, 1, 1, 12, 0, 0)
    junction = green_junction()
    start_transition(junction, (Direction.EAST, Direction.WEST), started_at)

    assert junction.phase is Phase.YELLOW
    assert not advance_phase(junction, started_at + timedelta(seconds=4, milliseconds=999))
    assert junction.phase is Phase.YELLOW

    assert advance_phase(junction, started_at + timedelta(seconds=5))
    assert junction.phase is Phase.ALL_RED
    assert set(junction.desired_signals.values()) == {SignalState.ALL_RED}


def test_all_red_phase_lasts_at_least_two_seconds() -> None:
    started_at = datetime(2026, 1, 1, 12, 0, 0)
    junction = green_junction()
    start_transition(junction, (Direction.EAST, Direction.WEST), started_at)
    advance_phase(junction, started_at + timedelta(seconds=5))
    all_red_started_at = junction.phase_started_at
    assert all_red_started_at is not None

    assert not advance_phase(
        junction, all_red_started_at + timedelta(seconds=1, milliseconds=999)
    )
    assert junction.phase is Phase.ALL_RED

    assert advance_phase(junction, all_red_started_at + timedelta(seconds=2))
    assert junction.phase is Phase.GREEN
    assert junction.desired_signals[Direction.EAST] is SignalState.GREEN
    assert junction.desired_signals[Direction.WEST] is SignalState.GREEN
    assert set(junction.actual_signals.values()) == {SignalState.RED}
    assert_no_conflicting_greens(junction.desired_signals)
