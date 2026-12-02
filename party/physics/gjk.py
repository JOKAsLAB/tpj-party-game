"""GJK (P6 p.16): the distance between two convex shapes, and their closest points."""

import math
from collections.abc import Callable

from party.physics.body import Body, Point, Polygon

MAX_ITERATIONS: int = 32  # a polygon of n corners needs about n; this is room to spare for rounding
TOLERANCE: float = 1e-10  # relative: a new support point no closer than this ends the search
TOUCHING: float = 1e-12  # squared distance below which the origin counts as reached: the shapes touch

Support = Callable[[float, float], Point]  # the point of a shape farthest along a direction


def polygon_support(body: Body, polygon: Polygon, dx: float, dy: float) -> Point:
    """The corner of a convex polygon, where the body has it in the world, that lies farthest along
    the direction (dx, dy). The direction is turned into the polygon's own frame, so its corners
    are never turned, and the corner found is turned back."""
    cos, sin = math.cos(body.angle), math.sin(body.angle)
    local_x, local_y = dx * cos + dy * sin, dy * cos - dx * sin
    best_x, best_y = polygon.points[0]
    best = best_x * local_x + best_y * local_y
    for x, y in polygon.points[1:]:
        along = x * local_x + y * local_y
        if along > best:
            best, best_x, best_y = along, x, y
    return body.x + best_x * cos - best_y * sin, body.y + best_x * sin + best_y * cos


def _nearest_on_segment(ax: float, ay: float, bx: float, by: float) -> tuple[float, float, float]:
    """The point of the segment from a to b nearest the origin, and where it is along the segment,
    from 0 at a to 1 at b."""
    ex, ey = bx - ax, by - ay
    length_squared = ex * ex + ey * ey
    along = 0.0 if length_squared == 0.0 else min(max(-(ax * ex + ay * ey) / length_squared, 0.0), 1.0)
    return ax + along * ex, ay + along * ey, along


def _reduce(simplex: list[Point]) -> tuple[float, float] | None:
    """Johnson's step in 2D: the point of the simplex (1 to 3 points of A - B) nearest the origin,
    keeping in `simplex` only the points needed to reach it. None when the triangle holds the
    origin: then A and B overlap."""
    if len(simplex) == 1:
        return simplex[0]
    if len(simplex) == 2:
        (ax, ay), (bx, by) = simplex
        x, y, along = _nearest_on_segment(ax, ay, bx, by)
        if along <= 0.0:
            del simplex[1]
        elif along >= 1.0:
            del simplex[0]
        return x, y
    (ax, ay), (bx, by), (cx, cy) = simplex
    side_ab = (bx - ax) * (0.0 - ay) - (by - ay) * (0.0 - ax)
    side_bc = (cx - bx) * (0.0 - by) - (cy - by) * (0.0 - bx)
    side_ca = (ax - cx) * (0.0 - cy) - (ay - cy) * (0.0 - cx)
    if (side_ab >= 0 and side_bc >= 0 and side_ca >= 0) or (side_ab <= 0 and side_bc <= 0 and side_ca <= 0):
        return None
    best: tuple[float, float, list[Point]] | None = None
    for first, second in ((0, 1), (1, 2), (2, 0)):
        (px, py), (qx, qy) = simplex[first], simplex[second]
        x, y, _along = _nearest_on_segment(px, py, qx, qy)
        if best is None or x * x + y * y < best[0] ** 2 + best[1] ** 2:
            best = (x, y, [simplex[first], simplex[second]])
    assert best is not None
    x, y, edge = best
    simplex[:] = edge
    _reduce(simplex)  # the edge's nearest point may be one of its ends: keep only that end
    return x, y


def gjk(support: Support) -> tuple[float, Point]:
    """GJK (Gilbert, Johnson and Keerthi; P6 p.16): the distance between two convex shapes A and B,
    given the support mapping of their Minkowski difference A - B (the point of A - B farthest along
    a direction, which is the farthest point of A along it minus the farthest of B against it).
    A and B are apart by the distance from the origin to A - B, and touch if A - B holds the
    origin. It keeps a simplex, one to three points of A - B, and moves it towards the origin: each
    time it asks for the support point along the direction to the origin, and keeps the points of
    the simplex nearest it. Returns the distance (0 when they touch or overlap) and the point of
    A - B nearest the origin, which is the closest point of A minus the closest of B."""
    vx, vy = support(1.0, 0.0)
    simplex: list[Point] = [(vx, vy)]
    for _ in range(MAX_ITERATIONS):
        squared = vx * vx + vy * vy
        if squared < TOUCHING:
            return 0.0, (vx, vy)
        wx, wy = support(-vx, -vy)
        if squared - (vx * wx + vy * wy) <= TOLERANCE * squared:  # no point of A - B is nearer: v is it
            return math.sqrt(squared), (vx, vy)
        simplex.append((wx, wy))
        nearest = _reduce(simplex)
        if nearest is None:
            return 0.0, (0.0, 0.0)
        vx, vy = nearest
    return math.sqrt(vx * vx + vy * vy), (vx, vy)


def gjk_point(body: Body, polygon: Polygon, x: float, y: float) -> tuple[float, Point]:
    """How far the point (x, y) is from a convex polygon, and the polygon's point nearest it, by
    GJK with B the point: A - B is the polygon moved by -(x, y). Distance 0 inside, with no depth:
    GJK finds that the shapes overlap, not how much."""
    distance, (nx, ny) = gjk(lambda dx, dy: _shifted(polygon_support(body, polygon, dx, dy), x, y))
    return distance, (nx + x, ny + y)


def gjk_polygons(a: Body, a_polygon: Polygon, b: Body, b_polygon: Polygon) -> float:
    """The distance between two convex polygons by GJK; 0 if they touch or overlap."""

    def support(dx: float, dy: float) -> Point:
        ax, ay = polygon_support(a, a_polygon, dx, dy)
        bx, by = polygon_support(b, b_polygon, -dx, -dy)
        return ax - bx, ay - by

    return gjk(support)[0]


def _shifted(point: Point, x: float, y: float) -> Point:
    return point[0] - x, point[1] - y
