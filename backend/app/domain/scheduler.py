"""Deterministic phase scoring.
score = queue*W_Q + max_priority*W_P + wait_seconds*W_W + starvation_bonus
Document weights in README.
"""

def score_phase(junction, axis, now) -> float: ...
def choose_next_axis(junction, now): ...
