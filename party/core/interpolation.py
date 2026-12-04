"""Values between two states, for drawing between ticks."""


def lerp(start: float, end: float, alpha: float) -> float:
    """Linear interpolation: `start` at alpha 0, `end` at alpha 1."""
    return start + (end - start) * alpha
