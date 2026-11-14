import json
import unittest
from typing import Any

from party.minigames.hockey.obstacles import ARENA_OBSTACLES, load_obstacles
from party.physics.body import Compound, Polygon

L_OUTLINE: list[list[float]] = [[0, 0], [20, 0], [20, 100], [80, 100], [80, 120], [0, 120]]
BAR_OUTLINE: list[list[float]] = [[-50, -8], [50, -8], [50, 8], [-50, 8]]
GREY: list[int] = [120, 130, 150]


def _data() -> dict[str, Any]:
    """Two types and three obstacles; both bars share one type."""
    return {
        "types": {
            "l_piece": {"outline": L_OUTLINE, "restitution": 1.0, "colour": GREY},
            "bar": {"outline": BAR_OUTLINE, "restitution": 0.6, "colour": GREY},
        },
        "arena": [
            {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
            {"type": "bar", "x": 300, "y": 480, "angle": 0.5},
            {"type": "bar", "x": 500, "y": 480, "angle": -0.5},
        ],
    }


def _load(data: dict[str, Any]) -> tuple[Any, ...]:
    return load_obstacles(json.dumps(data))


class LoadObstaclesTest(unittest.TestCase):
    def test_obstacles_of_one_type_share_the_type_object(self) -> None:
        _, left_bar, right_bar = _load(_data())
        self.assertIs(left_bar.kind, right_bar.kind)
        self.assertEqual((left_bar.x, left_bar.y, left_bar.angle), (300.0, 480.0, 0.5))
        self.assertEqual(left_bar.kind.restitution, 0.6)

    def test_a_concave_outline_becomes_a_compound_and_a_convex_one_a_polygon(self) -> None:
        l_piece, bar, _ = _load(_data())
        self.assertIsInstance(l_piece.kind.shape, Compound)
        self.assertIsInstance(bar.kind.shape, Polygon)

    def test_mistakes_in_the_file_are_refused_when_it_loads(self) -> None:
        def unknown_type(data: dict[str, Any]) -> None:
            data["arena"][0]["type"] = "tower"

        def missing_field(data: dict[str, Any]) -> None:
            del data["types"]["bar"]["restitution"]

        def bad_colour(data: dict[str, Any]) -> None:
            data["types"]["bar"]["colour"] = [300, 0, 0]

        def crossed_outline(data: dict[str, Any]) -> None:
            data["types"]["bar"]["outline"] = [[0, 0], [10, 10], [10, 0], [0, 10]]

        def bouncier_than_one(data: dict[str, Any]) -> None:
            data["types"]["bar"]["restitution"] = 1.5

        for mistake in (unknown_type, missing_field, bad_colour, crossed_outline, bouncier_than_one):
            with self.subTest(mistake.__name__):
                data = _data()
                mistake(data)
                with self.assertRaises(ValueError):
                    _load(data)

    def test_the_arena_file_has_the_l_and_turned_bars(self) -> None:
        kinds = {obstacle.kind.name: obstacle for obstacle in ARENA_OBSTACLES}
        self.assertIsInstance(kinds["l_piece"].kind.shape, Compound)
        self.assertIsInstance(kinds["bar"].kind.shape, Polygon)
        self.assertTrue(any(obstacle.angle != 0.0 for obstacle in ARENA_OBSTACLES))


if __name__ == "__main__":
    unittest.main()
