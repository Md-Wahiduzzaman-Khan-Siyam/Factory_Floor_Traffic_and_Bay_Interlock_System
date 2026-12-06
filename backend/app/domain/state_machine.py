"""Signal phase transitions + hard safety invariants (pure, synchronous, unit-testable).

Rules: GREEN -> YELLOW (5s) -> ALL_RED (2s) -> GREEN. Direct GREEN->GREEN forbidden.
N+S and E+W must never be GREEN together.
"""

YELLOW_SECONDS = 5
ALL_RED_SECONDS = 2

class SafetyViolation(Exception): ...

def assert_no_conflicting_greens(signals) -> None: ...
def next_phase(junction, now): ...   # returns (new_signals, next_deadline)
