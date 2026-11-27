import random
import unittest

from party.physics.body import Point, Polygon
from party.physics.concave import convex_hull, convex_parts, make_compound

L_OUTLINE: tuple[Point, ...] = ((0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0))
L_HULL: set[Point] = {(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 3.0), (0.0, 3.0)}
U_OUTLINE: tuple[Point, ...] = (
    (0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (2.0, 3.0), (2.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0),
)
SQUARE: tuple[Point, ...] = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
CLOUD_SEED: int = 2026
CLOUD_SIZE: int = 200
CLOUD_SPAN: float = 100.0
INSIDE_TOLERANCE: float = 1e-9


def _area(points: tuple[Point, ...]) -> float:
    """Shoelace formula: positive when the points go anticlockwise (with y up)."""
    count = len(points)
    return sum(
        points[i][0] * points[(i + 1) % count][1] - points[(i + 1) % count][0] * points[i][1]
        for i in range(count)
    ) / 2


def _inside(outline: tuple[Point, ...], point: Point) -> bool:
    """Inside an anticlockwise convex outline, or on its edge."""
    count = len(outline)
    for i in range(count):
        (ax, ay), (bx, by) = outline[i], outline[(i + 1) % count]
        if (bx - ax) * (point[1] - ay) - (by - ay) * (point[0] - ax) < -INSIDE_TOLERANCE:
            return False
    return True


class ConvexHullTest(unittest.TestCase):
    def test_inner_points_and_points_on_an_edge_are_left_out(self) -> None:
        points = (*SQUARE, (1.0, 1.0), (0.5, 1.5), (1.0, 0.0), (2.0, 1.0))
        hull = convex_hull(points)
        self.assertEqual(set(hull), set(SQUARE))
        self.assertGreater(_area(hull), 0.0)

    def test_the_hull_of_the_l_closes_its_inner_corner(self) -> None:
        self.assertEqual(set(convex_hull(L_OUTLINE)), L_HULL)

    def test_the_hull_of_a_cloud_is_convex_and_holds_every_point(self) -> None:
        generator = random.Random(CLOUD_SEED)
        cloud = tuple(
            (generator.uniform(0, CLOUD_SPAN), generator.uniform(0, CLOUD_SPAN)) for _ in range(CLOUD_SIZE)
        )
        hull = convex_hull(cloud)
        Polygon(hull)
        self.assertTrue(all(_inside(hull, point) for point in cloud))

    def test_points_in_a_line_have_no_hull(self) -> None:
        with self.assertRaises(ValueError):
            convex_hull(((0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 3.0)))


class ConvexPartsTest(unittest.TestCase):
    def assertSplits(self, outline: tuple[Point, ...], parts_expected: int) -> None:
        parts = convex_parts(outline)
        self.assertEqual(len(parts), parts_expected)
        for part in parts:
            Polygon(part)
        self.assertAlmostEqual(sum(abs(_area(part)) for part in parts), abs(_area(outline)))

    def test_the_l_splits_into_two_rectangles(self) -> None:
        self.assertSplits(L_OUTLINE, 2)
        self.assertTrue(all(len(part) == 4 for part in convex_parts(L_OUTLINE)))

    def test_the_outline_can_go_either_way_round(self) -> None:
        self.assertSplits(tuple(reversed(L_OUTLINE)), 2)

    def test_each_inner_corner_adds_at_most_one_part(self) -> None:
        self.assertSplits(U_OUTLINE, 3)

    def test_a_convex_outline_is_one_part(self) -> None:
        self.assertSplits(SQUARE, 1)

    def test_an_outline_that_crosses_itself_is_rejected(self) -> None:
        bow_tie = ((0.0, 0.0), (2.0, 2.0), (2.0, 0.0), (0.0, 2.0))
        with self.assertRaises(ValueError):
            convex_parts(bow_tie)


class MakeCompoundTest(unittest.TestCase):
    def test_the_l_becomes_a_hull_and_two_parts(self) -> None:
        compound = make_compound(L_OUTLINE)
        self.assertEqual(set(compound.hull.points), L_HULL)
        self.assertEqual(len(compound.parts), 2)

    def test_a_convex_outline_is_not_a_compound(self) -> None:
        with self.assertRaises(ValueError):
            make_compound(SQUARE)


if __name__ == "__main__":
    unittest.main()
