import math
import unittest

from party.physics.body import Body, Circle, Compound, Polygon
from party.physics.collision import Hit, collide

RADIUS: float = 1.0
HALF: float = 1.0  # half the side of the test square
SQUARE: Polygon = Polygon(((-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)))
SQUARE_OTHER_WAY: Polygon = Polygon(tuple(reversed(SQUARE.points)))
DIAMOND_ANGLE: float = math.pi / 4  # the square turned so that its corners point along the axes
SQRT_HALF: float = math.sqrt(0.5)
L_PIECE: Compound = Compound(  # an upright bar 1 wide and 3 tall, with a foot 2 long to its right
    hull=Polygon(((0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 3.0), (0.0, 3.0))),
    parts=(
        Polygon(((0.0, 0.0), (1.0, 0.0), (1.0, 3.0), (0.0, 3.0))),
        Polygon(((1.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0))),
    ),
)
SMALL_RADIUS: float = 0.2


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


class CompoundTest(HitTestCase):
    def test_a_circle_inside_the_hull_but_in_the_notch_misses(self) -> None:
        notch = Body(Circle(SMALL_RADIUS), 1.9, 1.9)  # above the foot, right of the bar, under the hull
        self.assertIsNone(collide(Body(L_PIECE, 0.0, 0.0), notch))

    def test_a_circle_on_one_part_is_pushed_out_of_that_part(self) -> None:
        on_the_foot = Body(Circle(SMALL_RADIUS), 2.0, 1.15)
        self.assertHit(collide(Body(L_PIECE, 0.0, 0.0), on_the_foot), 0.0, 1.0, SMALL_RADIUS - 0.15)

    def test_in_the_inner_corner_the_deepest_part_decides(self) -> None:
        corner = Body(Circle(SMALL_RADIUS), 1.12, 1.1)  # 0.12 from the bar, 0.1 above the foot
        self.assertHit(collide(Body(L_PIECE, 0.0, 0.0), corner), 0.0, 1.0, SMALL_RADIUS - 0.1)

    def test_a_circle_far_from_the_hull_misses(self) -> None:
        self.assertIsNone(collide(Body(L_PIECE, 0.0, 0.0), Body(Circle(SMALL_RADIUS), 5.0, 5.0)))

    def test_the_parts_move_and_turn_with_the_body(self) -> None:
        turned = Body(L_PIECE, 10.0, 0.0, angle=math.pi / 2)  # the foot now points up, along y
        above_the_foot_end = Body(Circle(SMALL_RADIUS), 9.5, 3.15)
        self.assertHit(collide(turned, above_the_foot_end), 0.0, 1.0, SMALL_RADIUS - 0.15)

    def test_a_polygon_on_the_foot_and_the_order_flips_the_normal(self) -> None:
        box = _square(2.0, 1.4)  # its bottom face is at y = 0.4, 0.6 into the foot
        piece = Body(L_PIECE, 0.0, 0.0)
        self.assertHit(collide(piece, box), 0.0, 1.0, 0.6)
        self.assertHit(collide(box, piece), 0.0, -1.0, 0.6)


if __name__ == "__main__":
    unittest.main()
