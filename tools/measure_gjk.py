"""GJK against the tests the physics had before it: how long each takes, and whether they agree.

Run from the repository root: python -m tools.measure_gjk
"""

import math
import random
import time
from collections.abc import Callable

from party.physics.body import Body, Polygon
from party.physics.collision import _polygon_point, collide
from party.physics.gjk import gjk_point, gjk_polygons

PAIRS: int = 20_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
SEED: int = 34
AGREE_PLACES: float = 1e-6  # world units: two distances closer than this agree
NS_PER_US: int = 1_000
MIN_CORNERS: int = 3
MAX_CORNERS: int = 7
MIN_REACH: float = 8.0  # world units from a polygon's centre to its corners
MAX_REACH: float = 30.0
SPREAD: float = 70.0  # world units: how far apart the random shapes are placed


def _polygon(chance: random.Random) -> Polygon:
    """A random convex polygon: corners round a circle at increasing angles, kept if strictly convex."""
    while True:
        angles = sorted(chance.uniform(0.0, math.tau) for _ in range(chance.randint(MIN_CORNERS, MAX_CORNERS)))
        points = tuple(
            (reach * math.cos(angle), reach * math.sin(angle))
            for angle, reach in ((angle, chance.uniform(MIN_REACH, MAX_REACH)) for angle in angles)
        )
        try:
            return Polygon(points)
        except ValueError:
            continue


def _body(chance: random.Random, polygon: Polygon) -> Body:
    x, y = chance.uniform(-SPREAD, SPREAD), chance.uniform(-SPREAD, SPREAD)
    return Body(polygon, x, y, angle=chance.uniform(0, math.tau))


def _fastest_us(run: Callable[[], object], count: int) -> float:
    """Microseconds per call of the fastest of REPEATS runs of `count` calls."""
    best = math.inf
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        run()
        best = min(best, (time.perf_counter_ns() - started) / count / NS_PER_US)
    return best


def main() -> None:
    chance = random.Random(SEED)
    points: list[tuple[Body, Polygon, float, float]] = []
    for _ in range(PAIRS):
        polygon = _polygon(chance)
        body = _body(chance, polygon)
        points.append((body, polygon, chance.uniform(-2 * SPREAD, 2 * SPREAD), chance.uniform(-2 * SPREAD, 2 * SPREAD)))
    pairs: list[tuple[Body, Polygon, Body, Polygon]] = []
    for _ in range(PAIRS):
        first, second = _polygon(chance), _polygon(chance)
        pairs.append((_body(chance, first), first, _body(chance, second), second))

    agree_point = sum(
        1 for body, polygon, x, y in points
        if abs(gjk_point(body, polygon, x, y)[0] - max(_polygon_point(body, polygon, x, y)[2], 0.0)) < AGREE_PLACES
    )
    agree_pair = sum(1 for a, ap, b, bp in pairs if (gjk_polygons(a, ap, b, bp) > 0.0) == (collide(a, b) is None))
    edges_us = _fastest_us(lambda: [_polygon_point(b, p, x, y) for b, p, x, y in points], PAIRS)
    gjk_point_us = _fastest_us(lambda: [gjk_point(b, p, x, y) for b, p, x, y in points], PAIRS)
    sat_us = _fastest_us(lambda: [collide(a, b) for a, _ap, b, _bp in pairs], PAIRS)
    gjk_pair_us = _fastest_us(lambda: [gjk_polygons(a, ap, b, bp) for a, ap, b, bp in pairs], PAIRS)

    print(f"{PAIRS} random pairs, seed {SEED}, fastest of {REPEATS}")
    print(f"point to polygon:   edges {edges_us:.2f} us, GJK {gjk_point_us:.2f} us; agree {agree_point}/{PAIRS}")
    print(f"polygon to polygon: SAT {sat_us:.2f} us, GJK {gjk_pair_us:.2f} us; agree {agree_pair}/{PAIRS}")


if __name__ == "__main__":
    main()
