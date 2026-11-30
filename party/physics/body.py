"""Rigid bodies and their shapes, in world units, without pygame."""

import math
from dataclasses import dataclass

Point = tuple[float, float]

MIN_POLYGON_POINTS: int = 3
MIN_COMPOUND_PARTS: int = 2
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


def _covers(outline: tuple[Point, ...], point: Point) -> bool:
    """The point is inside the convex outline, or on an edge (closer than MIN_EDGE_LENGTH): its
    signed distance to every edge line has the same sign."""
    px, py = point
    count = len(outline)
    side_sign = 0
    for i in range(count):
        ax, ay = outline[i]
        bx, by = outline[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        side = (edge_x * (py - ay) - edge_y * (px - ax)) / math.hypot(edge_x, edge_y)
        if abs(side) <= MIN_EDGE_LENGTH:
            continue
        sign = 1 if side > 0 else -1
        if side_sign and sign != side_sign:
            return False
        side_sign = sign
    return True


@dataclass(frozen=True, slots=True)
class Compound:
    """A concave shape, like the L: its convex parts (convex decomposition, P6 p.12) and their
    convex hull (P6 p.11). The collision tries the hull first, which is cheap: whatever misses
    the hull misses every part."""

    hull: Polygon
    parts: tuple[Polygon, ...]

    def __post_init__(self) -> None:
        if len(self.parts) < MIN_COMPOUND_PARTS:
            raise ValueError(
                f"a compound needs {MIN_COMPOUND_PARTS} parts, got {len(self.parts)}; one convex part is a Polygon"
            )
        if not all(_covers(self.hull.points, point) for part in self.parts for point in part.points):
            raise ValueError("every part must lie inside the hull")


Shape = Circle | Polygon | Compound


@dataclass(slots=True, eq=False)
class Body:
    """A rigid body. Mutable on purpose: the physics changes it in place every step instead of
    making a new one. eq=False makes two bodies with the same values still two bodies.
    `restitution` is how bouncy a hit is, from 0 to 1 (ADR 0012). `friction` is the speed the
    body loses each second while it slides, in world units per second per second. `z` is the
    height above the ground and `vz` the speed upwards (ballistics, ficha; ADR 0036): x and y are
    where the body's shadow is."""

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
    z: float = 0.0
    vz: float = 0.0

    def __post_init__(self) -> None:
        if not self.mass > 0:
            raise ValueError(f"mass must be positive, got {self.mass}")
        if not MIN_RESTITUTION <= self.restitution <= MAX_RESTITUTION:
            raise ValueError(
                f"restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {self.restitution}"
            )
        if not (math.isfinite(self.friction) and self.friction >= 0):
            raise ValueError(f"friction must be finite and not negative, got {self.friction}")
        if not (math.isfinite(self.z) and self.z >= 0):
            raise ValueError(f"z must be finite and not negative, got {self.z}")
        if not math.isfinite(self.vz):
            raise ValueError(f"vz must be finite, got {self.vz}")
        if self.z == 0.0 and self.vz < 0.0:
            raise ValueError(f"a body on the ground cannot move down, got vz {self.vz}")
        if self.is_static and self.is_airborne:
            raise ValueError("a static body must stay on the ground")

    @property
    def is_airborne(self) -> bool:
        """Above the ground, or leaving it. In the air gravity pulls the body, nothing touches
        it and the ground's friction does not slow it down (ADR 0036)."""
        return self.z > 0.0 or self.vz > 0.0

    @property
    def inverse_mass(self) -> float:
        """1 / mass, which is what an impulse needs (P6 p.2: a = F / m). A static body gives 0:
        no impulse moves it, as if its mass were infinite."""
        return 0.0 if self.is_static else 1.0 / self.mass
