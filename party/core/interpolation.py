"""Values between two states, for drawing between ticks."""

import math


def lerp(start: float, end: float, alpha: float) -> float:
    """Linear interpolation: `start` at alpha 0, `end` at alpha 1."""
    return start + (end - start) * alpha


def lerp_angle(start: float, end: float, alpha: float) -> float:
    """Like `lerp`, but the short way round: from 170° to -170° turns 20°, not 340°."""
    return start + math.remainder(end - start, math.tau) * alpha
