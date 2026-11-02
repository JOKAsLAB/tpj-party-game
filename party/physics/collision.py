"""Narrow phase (P6 p.9): do two bodies overlap, and if so, along which normal and how deep."""

import math

from party.physics.body import Body, Circle, Compound, Point, Polygon, Shape

Hit = tuple[float, float, float]  # normal x, normal y (a unit vector from a to b), depth

SAME_CENTRE_NORMAL: tuple[float, float] = (1.0, 0.0)  # any unit vector will do when the centres meet


def collide(a: Body, b: Body) -> Hit | None:
    """Narrow phase (P6 p.9): picks the test by the pair of shapes. The normal always goes from
    `a` to `b`, whatever the order of the shapes."""
    return _shapes(a, a.shape, b, b.shape)


def _shapes(a: Body, a_shape: Shape, b: Body, b_shape: Shape) -> Hit | None:
    """The test for this pair of shapes. The shapes come apart from the bodies so that each part
    of a compound can stand in for the whole, at the compound's position and angle."""
    if isinstance(a_shape, Compound):
        return _compound(a, a_shape, b, b_shape)
    if isinstance(b_shape, Compound):
        return _reversed(_compound(b, b_shape, a, a_shape))
    if isinstance(a_shape, Circle):
        if isinstance(b_shape, Circle):
            return _circle_circle(a, a_shape.radius, b, b_shape.radius)
        return _reversed(_polygon_circle(b, b_shape, a, a_shape.radius))
    if isinstance(b_shape, Circle):
        return _polygon_circle(a, a_shape, b, b_shape.radius)
    return _polygon_polygon(a, a_shape, b, b_shape)


def _compound(body: Body, compound: Compound, other: Body, other_shape: Shape) -> Hit | None:
    """A concave shape against anything: the hull first, as the quick test (P6 p.11); only if it
    hits, each convex part, as the exact test (P6 p.12). Of the parts that touch, the deepest
    gives the normal and the depth."""
    if _shapes(body, compound.hull, other, other_shape) is None:
        return None
    deepest: Hit | None = None
    for part in compound.parts:
        hit = _shapes(body, part, other, other_shape)
        if hit is not None and (deepest is None or hit[2] > deepest[2]):
            deepest = hit
    return deepest


def _reversed(hit: Hit | None) -> Hit | None:
    if hit is None:
        return None
    normal_x, normal_y, depth = hit
    return -normal_x, -normal_y, depth


def _circle_circle(a: Body, a_radius: float, b: Body, b_radius: float) -> Hit | None:
    """Two circles overlap when their centres are closer than the sum of the radii. Squared
    distances first, so pairs far apart need no square root."""
    dx = b.x - a.x
    dy = b.y - a.y
    reach = a_radius + b_radius
    distance_squared = dx * dx + dy * dy
    if distance_squared >= reach * reach:
        return None
    distance = math.sqrt(distance_squared)
    if distance == 0.0:
        normal_x, normal_y = SAME_CENTRE_NORMAL
    else:
        normal_x, normal_y = dx / distance, dy / distance
    return normal_x, normal_y, reach - distance


def _winding(points: tuple[Point, ...]) -> float:
    """1 if the points go anticlockwise (with y up), -1 if clockwise. A convex polygon turns the
    same way at every corner, so the first corner is enough."""
    (ax, ay), (bx, by), (cx, cy) = points[0], points[1], points[2]
    return 1.0 if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) > 0 else -1.0


def _polygon_circle(body: Body, polygon: Polygon, circle: Body, radius: float) -> Hit | None:
    """Circle against a convex polygon (P6 pp.9-10): the point of the polygon closest to the
    centre gives the normal and the depth; a centre inside leaves through the nearest edge. It
    works in the polygon's own frame: only the centre is turned, never the corners. The normal
    goes from the polygon to the circle."""
    cos, sin = math.cos(body.angle), math.sin(body.angle)
    dx, dy = circle.x - body.x, circle.y - body.y
    centre_x, centre_y = dx * cos + dy * sin, dy * cos - dx * sin
    points = polygon.points
    count = len(points)
    winding = _winding(points)
    inside = True
    nearest_edge_distance = -math.inf
    edge_normal_x = edge_normal_y = 0.0
    closest_squared = math.inf
    closest_x = closest_y = 0.0
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        length_squared = edge_x * edge_x + edge_y * edge_y
        length = math.sqrt(length_squared)
        normal_x, normal_y = winding * edge_y / length, -winding * edge_x / length  # outwards
        to_x, to_y = centre_x - ax, centre_y - ay
        distance = to_x * normal_x + to_y * normal_y  # above 0 on the outer side of this edge
        if distance > 0.0:
            inside = False
        if distance > nearest_edge_distance:
            nearest_edge_distance, edge_normal_x, edge_normal_y = distance, normal_x, normal_y
        along = min(max((to_x * edge_x + to_y * edge_y) / length_squared, 0.0), 1.0)
        point_x, point_y = ax + along * edge_x, ay + along * edge_y
        squared = (centre_x - point_x) ** 2 + (centre_y - point_y) ** 2
        if squared < closest_squared:
            closest_squared, closest_x, closest_y = squared, point_x, point_y
    if inside:
        normal_x, normal_y = edge_normal_x, edge_normal_y
        depth = radius - nearest_edge_distance
    else:
        if closest_squared >= radius * radius:
            return None
        distance = math.sqrt(closest_squared)
        normal_x, normal_y = (centre_x - closest_x) / distance, (centre_y - closest_y) / distance
        depth = radius - distance
    return normal_x * cos - normal_y * sin, normal_x * sin + normal_y * cos, depth


def _polygon_polygon(a: Body, a_polygon: Polygon, b: Body, b_polygon: Polygon) -> Hit | None:
    """SAT (P6 pp.13-15): two convex polygons are apart if and only if some axis keeps their
    shadows apart, and for polygons it is enough to try the edge normals of both. If no axis
    separates them, the one with the least overlap is the normal and that overlap is the depth."""
    a_cos, a_sin = math.cos(a.angle), math.sin(a.angle)
    b_cos, b_sin = math.cos(b.angle), math.sin(b.angle)
    on_a = _least_overlap(a, a_polygon, a_cos, a_sin, b, b_polygon, b_cos, b_sin)
    if on_a is None:
        return None
    on_b = _least_overlap(b, b_polygon, b_cos, b_sin, a, a_polygon, a_cos, a_sin)
    if on_b is None:
        return None
    normal_x, normal_y, depth = on_a if on_a[2] <= on_b[2] else on_b
    a_low, a_high = _project(a, a_polygon, a_cos, a_sin, normal_x, normal_y)
    b_low, b_high = _project(b, b_polygon, b_cos, b_sin, normal_x, normal_y)
    if b_low + b_high < a_low + a_high:  # b's shadow is behind a's: turn the normal round
        normal_x, normal_y = -normal_x, -normal_y
    return normal_x, normal_y, depth


def _least_overlap(
    owner: Body, owner_polygon: Polygon, owner_cos: float, owner_sin: float,
    other: Body, other_polygon: Polygon, other_cos: float, other_sin: float,
) -> Hit | None:
    """Try each edge normal of `owner` as the separating axis. None as soon as one separates the
    two shadows; otherwise the axis, in world coordinates, with the least overlap, and the overlap."""
    points = owner_polygon.points
    count = len(points)
    winding = _winding(points)
    least = math.inf
    least_x = least_y = 0.0
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        length = math.hypot(edge_x, edge_y)
        local_x, local_y = winding * edge_y / length, -winding * edge_x / length
        axis_x = local_x * owner_cos - local_y * owner_sin
        axis_y = local_x * owner_sin + local_y * owner_cos
        owner_low, owner_high = _project(owner, owner_polygon, owner_cos, owner_sin, axis_x, axis_y)
        other_low, other_high = _project(other, other_polygon, other_cos, other_sin, axis_x, axis_y)
        overlap = min(owner_high, other_high) - max(owner_low, other_low)
        if overlap <= 0.0:
            return None
        if overlap < least:
            least, least_x, least_y = overlap, axis_x, axis_y
    return least_x, least_y, least


def _project(
    body: Body, polygon: Polygon, cos: float, sin: float, axis_x: float, axis_y: float
) -> tuple[float, float]:
    """The shadow of a polygon on a world axis, as (lowest, highest). The axis is turned into the
    polygon's frame instead of turning every corner into the world."""
    local_x = axis_x * cos + axis_y * sin
    local_y = axis_y * cos - axis_x * sin
    points = polygon.points
    first_x, first_y = points[0]
    lowest = highest = first_x * local_x + first_y * local_y
    for i in range(1, len(points)):
        x, y = points[i]
        shadow = x * local_x + y * local_y
        if shadow < lowest:
            lowest = shadow
        elif shadow > highest:
            highest = shadow
    offset = body.x * axis_x + body.y * axis_y
    return offset + lowest, offset + highest
