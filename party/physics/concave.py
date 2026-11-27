"""Concave outlines, like the hockey L, turned into shapes the physics can test: the convex hull
and the convex parts, joined in a `Compound`. Runs once, when a piece is made, never per tick."""

import math
from collections.abc import Sequence

from party.physics.body import COLLINEAR_SINE, MIN_EDGE_LENGTH, MIN_POLYGON_POINTS, Compound, Point, Polygon


def convex_hull(points: Sequence[Point]) -> tuple[Point, ...]:
    """Quickhull (P6 p.11): the leftmost and rightmost points are on the hull; the point farthest
    from the line between them is too, and splits the rest into two smaller problems. Average
    O(n log n). Anticlockwise (with y up), without points inside or on an edge."""
    left, right = min(points), max(points)
    hull = (left, *_chain(left, right, points), right, *_chain(right, left, points))
    if len(hull) < MIN_POLYGON_POINTS:
        raise ValueError("the points are all in a line and have no hull")
    return hull


def _chain(start: Point, end: Point, points: Sequence[Point]) -> list[Point]:
    """The hull points to the right of the line from `start` to `end`, in order from one to the
    other. Points closer to the line than MIN_EDGE_LENGTH count as on it."""
    (sx, sy), (ex, ey) = start, end
    length = math.hypot(ex - sx, ey - sy)
    outside: list[Point] = []
    farthest = start
    farthest_distance = MIN_EDGE_LENGTH
    for point in points:
        distance = ((point[0] - sx) * (ey - sy) - (point[1] - sy) * (ex - sx)) / length  # >0 to the right
        if distance > MIN_EDGE_LENGTH:
            outside.append(point)
            if distance > farthest_distance:
                farthest, farthest_distance = point, distance
    if not outside:
        return []
    return [*_chain(start, farthest, outside), farthest, *_chain(farthest, end, outside)]


def convex_parts(outline: Sequence[Point]) -> tuple[tuple[Point, ...], ...]:
    """Convex decomposition (P6 p.12): while a part has an inner (reflex) corner, cut it from that
    corner along its incoming edge, straight on until the cut meets the outline. Each cut leaves
    one inner corner fewer, so r inner corners give at most r + 1 parts; the L gives two
    rectangles. The outline must not cross itself."""
    points = _anticlockwise(_tidy(list(outline)))
    _check_simple(points)
    pending = [points]
    parts: list[tuple[Point, ...]] = []
    while pending:
        part = pending.pop()
        corner = _inner_corner(part)
        if corner is None:
            parts.append(tuple(part))
        else:
            pending.extend(_tidy(piece) for piece in _cut(part, corner))
    return tuple(parts)


def make_compound(outline: Sequence[Point]) -> Compound:
    """The `Compound` of a concave outline: its hull, for the quick test, and its convex parts,
    for the exact one. A convex outline is refused: it is a plain `Polygon`."""
    return Compound(Polygon(convex_hull(outline)), tuple(Polygon(part) for part in convex_parts(outline)))


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _turn(previous: Point, corner: Point, following: Point) -> float:
    """Above 0 if the outline turns left (anticlockwise, with y up) at `corner`, below 0 if right."""
    in_x, in_y = corner[0] - previous[0], corner[1] - previous[1]
    out_x, out_y = following[0] - corner[0], following[1] - corner[1]
    return _cross(in_x, in_y, out_x, out_y)


def _tidy(points: list[Point]) -> list[Point]:
    """Without repeated points and without points in a straight line with their neighbours, which
    a `Polygon` refuses. A cut leaves both behind."""
    changed = True
    while changed and len(points) >= MIN_POLYGON_POINTS:
        changed = False
        count = len(points)
        for i in range(count):
            previous, corner, following = points[i - 1], points[i], points[(i + 1) % count]
            before = math.hypot(corner[0] - previous[0], corner[1] - previous[1])
            after = math.hypot(following[0] - corner[0], following[1] - corner[1])
            straight = abs(_turn(previous, corner, following)) <= COLLINEAR_SINE * before * after
            if before < MIN_EDGE_LENGTH or straight:
                del points[i]
                changed = True
                break
    if len(points) < MIN_POLYGON_POINTS:
        raise ValueError("the outline has no area")
    return points


def _anticlockwise(points: list[Point]) -> list[Point]:
    """The same outline, anticlockwise (with y up), by the sign of its area (shoelace formula)."""
    count = len(points)
    twice_area = sum(_cross(*points[i], *points[(i + 1) % count]) for i in range(count))
    return points if twice_area > 0 else points[::-1]


def _check_simple(points: list[Point]) -> None:
    """No two edges that are not neighbours may cross: a self-crossing outline has no inside."""
    count = len(points)
    for i in range(count):
        a, b = points[i], points[(i + 1) % count]
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue  # the last edge is the first one's neighbour
            c, d = points[j], points[(j + 1) % count]
            if _turn(a, b, c) * _turn(a, b, d) < 0 and _turn(c, d, a) * _turn(c, d, b) < 0:
                raise ValueError("the outline crosses itself")


def _inner_corner(points: list[Point]) -> int | None:
    """The index of the first corner that turns right in an anticlockwise outline, or None if the
    outline is convex."""
    count = len(points)
    for i in range(count):
        if _turn(points[i - 1], points[i], points[(i + 1) % count]) < 0:
            return i
    return None


def _cut(points: list[Point], corner: int) -> tuple[list[Point], list[Point]]:
    """Split the outline with a cut from the inner `corner`, carrying on its incoming edge, to the
    nearest edge it meets. At an inner corner that line goes into the shape, so the cut is inside."""
    count = len(points)
    vx, vy = points[corner]
    px, py = points[corner - 1]
    dx, dy = vx - px, vy - py
    nearest = math.inf
    edge = -1
    for j in range(count):
        if j == corner or (j + 1) % count == corner:
            continue  # the two edges that meet at the corner
        (ax, ay), (bx, by) = points[j], points[(j + 1) % count]
        ex, ey = bx - ax, by - ay
        denominator = _cross(dx, dy, ex, ey)
        if abs(denominator) <= COLLINEAR_SINE * math.hypot(dx, dy) * math.hypot(ex, ey):
            continue  # parallel to the cut
        wx, wy = ax - vx, ay - vy
        along_cut = _cross(wx, wy, ex, ey) / denominator
        along_edge = _cross(wx, wy, dx, dy) / denominator
        if 0.0 < along_cut < nearest and 0.0 <= along_edge <= 1.0:
            nearest, edge = along_cut, j
    hit = (vx + nearest * dx, vy + nearest * dy)
    first = [points[corner], *_walk(points, corner + 1, edge), hit]
    second = [hit, *_walk(points, edge + 1, corner - 1), points[corner]]
    return first, second


def _walk(points: list[Point], start: int, stop: int) -> list[Point]:
    """The points from index `start` to `stop`, both included, going forward round the outline."""
    count = len(points)
    walked = [points[start % count]]
    index = start % count
    while index != stop % count:
        index = (index + 1) % count
        walked.append(points[index])
    return walked
