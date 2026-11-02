"""The physics shapes placed in the world, for drawing them as the physics sees them: the outlines
(the hitboxes) and the outward edge normals. Writes into lists it is given, so drawing every frame
makes no new ones."""

import math
from collections.abc import Sequence

from party.physics.body import Point

Corner = list[float]  # [x, y], written in place
Arrow = list[float]  # [from x, from y, to x, to y], written in place


def place(points: Sequence[Point], x: float, y: float, angle: float, into: Sequence[Corner]) -> None:
    """Turn body-space points by `angle`, then move them to (x, y), one corner of `into` per point:
    the 2D rotation x' = x cos - y sin, y' = x sin + y cos."""
    cos, sin = math.cos(angle), math.sin(angle)
    for corner, (local_x, local_y) in zip(into, points):
        corner[0] = x + local_x * cos - local_y * sin
        corner[1] = y + local_x * sin + local_y * cos


def edge_normals(corners: Sequence[Sequence[float]], length: float, into: Sequence[Arrow]) -> None:
    """For each edge of a convex outline, an arrow `length` long from the middle of the edge along
    its outward normal: the axes SAT tries (P6 p.15). Which side is out comes from the sign of the
    area (shoelace formula), so the corners may go either way round."""
    count = len(corners)
    twice_area = 0.0
    for i in range(count):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % count]
        twice_area += ax * by - bx * ay
    winding = 1.0 if twice_area > 0 else -1.0
    for i in range(count):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        scale = winding * length / math.hypot(edge_x, edge_y)
        arrow = into[i]
        arrow[0], arrow[1] = (ax + bx) / 2, (ay + by) / 2
        arrow[2], arrow[3] = arrow[0] + edge_y * scale, arrow[1] - edge_x * scale
