import math
import unittest

from party.physics.body import Body, Circle, Polygon
from party.physics.collision import Hit, collide

RADIUS: float = 1.0
HALF: float = 1.0  # half the side of the test square
SQUARE: Polygon = Polygon(((-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)))
SQUARE_OTHER_WAY: Polygon = Polygon(tuple(reversed(SQUARE.points)))
DIAMOND_ANGLE: float = math.pi / 4  # the square turned so that its corners point along the axes
SQRT_HALF: float = math.sqrt(0.5)


def _circle(x: float, y: float) -> Body:
    return Body(Circle(RADIUS), x, y)


def _square(x: float, y: float, angle: float = 0.0, shape: Polygon = SQUARE) -> Body:
    return Body(shape, x, y, angle=angle)


class HitTestCase(unittest.TestCase):
    def assertHit(self, hit: Hit | None, normal_x: float, normal_y: float, depth: float) -> None:
        if hit is None:
            self.fail("expected the bodies to overlap")
        self.assertAlmostEqual(hit[0], normal_x)
        self.assertAlmostEqual(hit[1], normal_y)
        self.assertAlmostEqual(hit[2], depth)


class CirclePolygonTest(HitTestCase):
    def test_circle_against_a_face_is_pushed_straight_out(self) -> None:
        self.assertHit(collide(_square(0.0, 0.0), _circle(1.5, 0.0)), 1.0, 0.0, 0.5)

    def test_the_normal_goes_from_the_first_body_to_the_second(self) -> None:
        self.assertHit(collide(_circle(1.5, 0.0), _square(0.0, 0.0)), -1.0, 0.0, 0.5)

    def test_circle_against_a_corner_is_pushed_away_from_the_corner(self) -> None:
        hit = collide(_square(0.0, 0.0), _circle(1.5, 1.5))
        self.assertHit(hit, SQRT_HALF, SQRT_HALF, RADIUS - math.hypot(0.5, 0.5))

    def test_circle_near_a_corner_but_not_touching_it_misses(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0), _circle(1.8, 1.8)))

    def test_circle_that_only_touches_or_is_apart_misses(self) -> None:
        for x in (HALF + RADIUS, HALF + RADIUS + 1.0):
            with self.subTest(x=x):
                self.assertIsNone(collide(_square(0.0, 0.0), _circle(x, 0.0)))

    def test_centre_inside_is_pushed_out_through_the_nearest_face(self) -> None:
        for shape in (SQUARE, SQUARE_OTHER_WAY):
            with self.subTest(points=shape.points):
                hit = collide(_square(0.0, 0.0, shape=shape), _circle(0.6, 0.0))
                self.assertHit(hit, 1.0, 0.0, RADIUS + HALF - 0.6)

    def test_the_polygon_turns_with_its_body(self) -> None:
        corner = HALF * math.sqrt(2)  # a diamond's corner, on the x axis
        hit = collide(_square(0.0, 0.0, DIAMOND_ANGLE), _circle(2.2, 0.0))
        self.assertHit(hit, 1.0, 0.0, RADIUS - (2.2 - corner))


class PolygonPolygonTest(HitTestCase):
    def test_overlapping_squares_part_along_the_axis_of_least_overlap(self) -> None:
        self.assertHit(collide(_square(0.0, 0.0), _square(1.5, 0.2)), 1.0, 0.0, 0.5)

    def test_squares_apart_on_one_axis_miss(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0), _square(2.5, 0.0)))

    def test_a_diagonal_gap_is_found_even_when_the_boxes_around_them_overlap(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0, DIAMOND_ANGLE), _square(1.9, 1.9)))

    def test_a_corner_into_a_turned_face_parts_along_that_face_normal(self) -> None:
        corner_along_normal = (0.4 + 0.4) * SQRT_HALF  # the square's nearest corner is (0.4, 0.4)
        hit = collide(_square(0.0, 0.0, DIAMOND_ANGLE), _square(1.4, 1.4))
        self.assertHit(hit, SQRT_HALF, SQRT_HALF, HALF - corner_along_normal)

    def test_swapping_the_bodies_flips_the_normal_and_keeps_the_depth(self) -> None:
        a = _square(0.0, 0.0, 0.3)
        b = _square(1.2, 0.9, -0.7, SQUARE_OTHER_WAY)
        forward = collide(a, b)
        if forward is None:
            self.fail("expected the bodies to overlap")
        self.assertHit(collide(b, a), -forward[0], -forward[1], forward[2])
        self.assertGreater((b.x - a.x) * forward[0] + (b.y - a.y) * forward[1], 0.0)


if __name__ == "__main__":
    unittest.main()
