"""Rigid bodies and their shapes, in world units, without pygame."""

import math
from dataclasses import dataclass

Point = tuple[float, float]

MIN_POLYGON_POINTS: int = 3
MIN_EDGE_LENGTH: float = 1e-6  # world units; a shorter edge has no reliable direction
COLLINEAR_SINE: float = 1e-9  # a corner straighter than this counts as collinear
MIN_RESTITUTION: float = 0.0  # the bodies stop together, like clay
MAX_RESTITUTION: float = 1.0  # they part as fast as they met, like an ideal ball


@dataclass(frozen=True, slots=True)
class Circle:
    radius: float

    def __post_init__(self) -> None:
        if not self.radius > 0:
            raise ValueError(f"radius must be positive, got {self.radius}")


def _is_strictly_convex(points: tuple[Point, ...]) -> bool:
    """Every corner turns the same way and the turns add up to one full turn.
    The second check rejects stars, whose corners all turn the same way twice round."""
    count = len(points)
    turn_sign = 0
    total_turn = 0.0
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        cx, cy = points[(i + 2) % count]
        edge_x, edge_y = bx - ax, by - ay
        next_x, next_y = cx - bx, cy - by
        edge_length = math.hypot(edge_x, edge_y)
        if edge_length < MIN_EDGE_LENGTH:
            return False
        cross = edge_x * next_y - edge_y * next_x
        if abs(cross) <= COLLINEAR_SINE * edge_length * math.hypot(next_x, next_y):
            return False
        sign = 1 if cross > 0 else -1
        if turn_sign and sign != turn_sign:
            return False
        turn_sign = sign
        total_turn += math.atan2(cross, edge_x * next_x + edge_y * next_y)
    return math.isclose(abs(total_turn), math.tau)


@dataclass(frozen=True, slots=True)
class Polygon:
    """Convex polygon in body coordinates. SAT works only on convex shapes (P6 pp.10, 13);
    a concave piece, like the L, is split into convex parts first (P6 p.12)."""

    points: tuple[Point, ...]

    def __post_init__(self) -> None:
        if len(self.points) < MIN_POLYGON_POINTS:
            raise ValueError(f"a polygon needs {MIN_POLYGON_POINTS} points, got {len(self.points)}")
        if not _is_strictly_convex(self.points):
            raise ValueError("polygon must be strictly convex, with no repeated or collinear points")


Shape = Circle | Polygon


@dataclass(slots=True, eq=False)
class Body:
    """A rigid body. Mutable on purpose: the physics changes it in place every step instead of
    making a new one. eq=False makes two bodies with the same values still two bodies.
    `restitution` is how bouncy a hit is, from 0 to 1 (ADR 0012). `friction` is the speed the
    body loses each second while it slides, in world units per second per second."""

    shape: Shape
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    mass: float = 1.0
    is_static: bool = False
    restitution: float = MAX_RESTITUTION
    friction: float = 0.0

    def __post_init__(self) -> None:
        if not self.mass > 0:
            raise ValueError(f"mass must be positive, got {self.mass}")
        if not MIN_RESTITUTION <= self.restitution <= MAX_RESTITUTION:
            raise ValueError(
                f"restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {self.restitution}"
            )
        if not (math.isfinite(self.friction) and self.friction >= 0):
            raise ValueError(f"friction must be finite and not negative, got {self.friction}")

    @property
    def inverse_mass(self) -> float:
        """1 / mass, which is what an impulse needs (P6 p.2: a = F / m). A static body gives 0:
        no impulse moves it, as if its mass were infinite."""
        return 0.0 if self.is_static else 1.0 / self.mass
