import math
import random
import unittest

from party.physics.body import Body, Circle, Polygon
from party.physics.collision import _polygon_point, collide
from party.physics.gjk import gjk_point, gjk_polygons

SQUARE: Polygon = Polygon(((-10.0, -10.0), (10.0, -10.0), (10.0, 10.0), (-10.0, 10.0)))
RANDOM_PAIRS: int = 1000  # random shapes compared with the tests the physics had before GJK
CHANCE_SEED: int = 34
PLACES: int = 6


def _random_polygon(chance: random.Random) -> Polygon:
    """A convex polygon: points round a circle at increasing angles, each at its own distance, kept
    only if strictly convex."""
    while True:
        count = chance.randint(3, 7)
        angles = sorted(chance.uniform(0.0, math.tau) for _ in range(count))
        points = tuple((r * math.cos(a), r * math.sin(a)) for a, r in ((a, chance.uniform(8.0, 30.0)) for a in angles))
        try:
            return Polygon(points)
        except ValueError:
            continue


class GjkPointTest(unittest.TestCase):
    def test_a_point_beside_an_edge_is_as_far_as_the_gap(self) -> None:
        body = Body(SQUARE, 0.0, 0.0, is_static=True)
        distance, (x, y) = gjk_point(body, SQUARE, 25.0, 3.0)
        self.assertAlmostEqual(distance, 15.0)
        self.assertAlmostEqual(x, 10.0)
        self.assertAlmostEqual(y, 3.0)

    def test_a_point_off_a_corner_is_nearest_the_corner(self) -> None:
        body = Body(SQUARE, 0.0, 0.0, is_static=True)
        distance, closest = gjk_point(body, SQUARE, 13.0, 14.0)
        self.assertAlmostEqual(distance, 5.0)
        self.assertAlmostEqual(closest[0], 10.0)
        self.assertAlmostEqual(closest[1], 10.0)

    def test_a_turned_and_moved_polygon(self) -> None:
        body = Body(SQUARE, 100.0, 50.0, angle=math.pi / 4, is_static=True)
        distance, _closest = gjk_point(body, SQUARE, 100.0 + 30.0, 50.0)  # the corner points along +x
        self.assertAlmostEqual(distance, 30.0 - 10.0 * math.sqrt(2.0))

    def test_a_point_inside_is_at_distance_zero(self) -> None:
        body = Body(SQUARE, 0.0, 0.0, is_static=True)
        self.assertEqual(gjk_point(body, SQUARE, 2.0, -3.0)[0], 0.0)

    def test_it_matches_the_closest_point_test_on_random_shapes(self) -> None:
        chance = random.Random(CHANCE_SEED)
        for pair in range(RANDOM_PAIRS):
            polygon = _random_polygon(chance)
            body = Body(polygon, chance.uniform(-50, 50), chance.uniform(-50, 50), angle=chance.uniform(0, math.tau))
            x, y = chance.uniform(-120, 120), chance.uniform(-120, 120)
            expected = _polygon_point(body, polygon, x, y)[2]
            with self.subTest(pair=pair):
                self.assertAlmostEqual(gjk_point(body, polygon, x, y)[0], max(expected, 0.0), places=PLACES)


class GjkPolygonsTest(unittest.TestCase):
    def test_two_squares_apart_are_as_far_as_the_gap(self) -> None:
        a = Body(SQUARE, 0.0, 0.0)
        b = Body(SQUARE, 35.0, 0.0)
        self.assertAlmostEqual(gjk_polygons(a, SQUARE, b, SQUARE), 15.0)

    def test_overlapping_squares_are_at_distance_zero(self) -> None:
        a = Body(SQUARE, 0.0, 0.0)
        b = Body(SQUARE, 12.0, 5.0, angle=0.3)
        self.assertEqual(gjk_polygons(a, SQUARE, b, SQUARE), 0.0)

    def test_it_agrees_with_sat_on_random_pairs(self) -> None:
        """Apart for GJK exactly when SAT finds a separating axis (P6 pp.13-15)."""
        chance = random.Random(CHANCE_SEED + 1)
        for pair in range(RANDOM_PAIRS):
            first, second = _random_polygon(chance), _random_polygon(chance)
            a = Body(first, 0.0, 0.0, angle=chance.uniform(0, math.tau))
            b = Body(second, chance.uniform(-70, 70), chance.uniform(-70, 70), angle=chance.uniform(0, math.tau))
            apart = gjk_polygons(a, first, b, second) > 0.0
            with self.subTest(pair=pair):
                self.assertEqual(apart, collide(a, b) is None)


class CircleAgainstPolygonTest(unittest.TestCase):
    def test_a_circle_touching_an_edge_gets_the_edges_normal_and_depth(self) -> None:
        square = Body(SQUARE, 0.0, 0.0, is_static=True)
        ball = Body(Circle(5.0), 13.0, 2.0)
        hit = collide(square, ball)
        assert hit is not None
        self.assertAlmostEqual(hit[0], 1.0)
        self.assertAlmostEqual(hit[1], 0.0)
        self.assertAlmostEqual(hit[2], 2.0)

    def test_a_circle_whose_centre_is_inside_still_gets_pushed_out(self) -> None:
        square = Body(SQUARE, 0.0, 0.0, is_static=True)
        ball = Body(Circle(5.0), 8.0, 0.0)  # the centre 2 inside the right edge
        hit = collide(square, ball)
        assert hit is not None
        self.assertAlmostEqual(hit[0], 1.0)
        self.assertAlmostEqual(hit[2], 7.0)
