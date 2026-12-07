"""Pure-Python signal safety rules and time-driven phase transitions."""

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta

from app.domain.models import Direction, Junction, Phase, SignalState

YELLOW_SECONDS = 5
ALL_RED_SECONDS = 2


class SafetyViolation(ValueError):
    """Raised when a requested signal change violates a safety invariant."""


def assert_no_conflicting_greens(
    signals: Mapping[Direction, SignalState],
) -> None:
    """Reject signals that give green to both crossing axes."""
    green = {
        direction
        for direction, state in signals.items()
        if state == SignalState.GREEN
    }
    north_south = {Direction.NORTH, Direction.SOUTH}
    east_west = {Direction.EAST, Direction.WEST}
    if green & north_south and green & east_west:
        raise SafetyViolation("North/south and east/west greens conflict")


def assert_valid_transition(
    previous: Mapping[Direction, SignalState],
    current: Mapping[Direction, SignalState],
) -> None:
    """Reject changing directly from one green phase to another."""
    assert_no_conflicting_greens(current)
    previous_green = {
        direction
        for direction, state in previous.items()
        if state == SignalState.GREEN
    }
    current_green = {
        direction
        for direction, state in current.items()
        if state == SignalState.GREEN
    }
    if previous_green and current_green and previous_green != current_green:
        raise SafetyViolation("Green phases must be separated by yellow and all-red")


def start_transition(
    junction: Junction,
    next_green_directions: Iterable[Direction],
    now: datetime,
    *,
    force_clearance: bool = False,
) -> None:
    """Begin the mandatory clearance sequence toward the requested directions."""
    assert_no_conflicting_greens(junction.desired_signals)
    target_directions = tuple(dict.fromkeys(next_green_directions))
    if not target_directions:
        raise SafetyViolation("At least one next green direction is required")
    assert_no_conflicting_greens(
        {direction: SignalState.GREEN for direction in target_directions}
    )
    if junction.phase is not Phase.GREEN:
        raise SafetyViolation("A transition can only start from a green phase")

    current_green = {
        direction
        for direction, state in junction.desired_signals.items()
        if state == SignalState.GREEN
    }
    if not current_green:
        raise SafetyViolation("The current phase has no green direction")
    if current_green == set(target_directions) and not force_clearance:
        raise SafetyViolation("The requested green phase is already active")

    previous_signals = junction.desired_signals.copy()
    junction.desired_signals = {
        direction: (
            SignalState.YELLOW
            if direction in current_green
            else SignalState.RED
        )
        for direction in Direction
    }
    assert_valid_transition(previous_signals, junction.desired_signals)
    junction.phase = Phase.YELLOW
    junction.phase_started_at = now
    junction.next_green_directions = target_directions


def advance_phase(junction: Junction, now: datetime) -> bool:
    """Advance one eligible phase; return whether a transition occurred."""
    if junction.phase_started_at is None or now < junction.phase_started_at:
        return False

    elapsed = now - junction.phase_started_at
    if junction.phase is Phase.YELLOW and elapsed >= timedelta(
        seconds=YELLOW_SECONDS
    ):
        junction.desired_signals = {
            direction: SignalState.ALL_RED for direction in Direction
        }
        junction.phase = Phase.ALL_RED
        junction.phase_started_at = now
        return True

    if (
        junction.phase is Phase.ALL_RED
        and junction.next_green_directions
        and elapsed >= timedelta(seconds=ALL_RED_SECONDS)
    ):
        previous_signals = junction.desired_signals.copy()
        junction.desired_signals = {
            direction: (
                SignalState.GREEN
                if direction in junction.next_green_directions
                else SignalState.RED
            )
            for direction in Direction
        }
        assert_valid_transition(previous_signals, junction.desired_signals)
        junction.phase = Phase.GREEN
        junction.phase_started_at = now
        junction.next_green_directions = ()
        return True

    return False
