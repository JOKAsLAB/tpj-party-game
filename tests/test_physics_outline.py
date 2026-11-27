import math
import unittest

from party.physics.body import Point
from party.physics.outline import Arrow, Corner, edge_normals, place

SQUARE: tuple[Point, ...] = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
LENGTH: float = 0.5


def _corners(count: int) -> list[Corner]:
    return [[0.0, 0.0] for _ in range(count)]


def _arrows(count: int) -> list[Arrow]:
    return [[0.0, 0.0, 0.0, 0.0] for _ in range(count)]


class PlaceTest(unittest.TestCase):
    def test_points_are_turned_then_moved(self) -> None:
        corners = _corners(len(SQUARE))
        place(SQUARE, 10.0, 5.0, math.pi / 2, corners)  # a quarter turn: (x, y) becomes (-y, x)
        expected = ((10.0, 5.0), (10.0, 7.0), (8.0, 7.0), (8.0, 5.0))
        for corner, (x, y) in zip(corners, expected):
            self.assertAlmostEqual(corner[0], x)
            self.assertAlmostEqual(corner[1], y)

    def test_the_same_buffer_is_written_again(self) -> None:
        corners = _corners(len(SQUARE))
        first = corners[0]
        place(SQUARE, 0.0, 0.0, 0.0, corners)
        place(SQUARE, 3.0, 0.0, 0.0, corners)
        self.assertIs(corners[0], first)
        self.assertEqual(corners[0], [3.0, 0.0])


class EdgeNormalsTest(unittest.TestCase):
    def test_each_arrow_leaves_the_middle_of_its_edge_outwards(self) -> None:
        expected = (
            (1.0, 0.0, 1.0, -LENGTH),  # bottom edge, with y up: out is down
            (2.0, 1.0, 2.0 + LENGTH, 1.0),
            (1.0, 2.0, 1.0, 2.0 + LENGTH),
            (0.0, 1.0, -LENGTH, 1.0),
        )
        for points in (SQUARE, tuple(reversed(SQUARE))):
            with self.subTest(points=points):
                arrows = _arrows(len(points))
                edge_normals([list(point) for point in points], LENGTH, arrows)
                for arrow in expected:
                    self.assertIn(list(arrow), arrows)


if __name__ == "__main__":
    unittest.main()
