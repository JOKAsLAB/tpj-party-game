import json
import unittest
from typing import Any

from party.minigames.hockey.bytecode import Op
from party.minigames.hockey.powerups import POWERUPS, load_powerups

BRAKE: list[Any] = ["PUCK_VX", ["PUSH", 0.5], "MUL", "PUCK_VY", ["PUSH", 0.5], "MUL", "SET_PUCK_VELOCITY"]
FREEZE: list[Any] = ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]


def _data() -> dict[str, Any]:
    return {
        "every_seconds": 6,
        "spots": [[400, 300], [200, 150]],
        "types": {
            "brake": {"colour": [120, 200, 255], "program": BRAKE},
            "freeze": {"colour": [200, 120, 255], "program": FREEZE},
        },
    }


def _load(data: dict[str, Any]) -> Any:
    return load_powerups(json.dumps(data))


class LoadPowerUpsTest(unittest.TestCase):
    def test_types_keep_the_file_order_and_their_programs_are_assembled(self) -> None:
        powerups = _load(_data())
        self.assertEqual([kind.name for kind in powerups.kinds], ["brake", "freeze"])
        self.assertEqual(powerups.kinds[0].code[:3], (Op.PUCK_VX, Op.PUSH, 0.5))
        self.assertEqual(powerups.spots, ((400.0, 300.0), (200.0, 150.0)))
        self.assertEqual(powerups.every_seconds, 6.0)

    def test_mistakes_in_the_file_are_refused_when_it_loads(self) -> None:
        def bad_program(data: dict[str, Any]) -> None:
            data["types"]["brake"]["program"] = ["MUL"]

        def bad_colour(data: dict[str, Any]) -> None:
            data["types"]["brake"]["colour"] = [0, 0]

        def no_spots(data: dict[str, Any]) -> None:
            data["spots"] = []

        def no_types(data: dict[str, Any]) -> None:
            data["types"] = {}

        def never(data: dict[str, Any]) -> None:
            data["every_seconds"] = 0

        for mistake in (bad_program, bad_colour, no_spots, no_types, never):
            with self.subTest(mistake.__name__):
                data = _data()
                mistake(data)
                with self.assertRaises(ValueError):
                    _load(data)

    def test_the_game_file_has_the_four_power_ups(self) -> None:
        self.assertEqual([kind.name for kind in POWERUPS.kinds], ["boost", "brake", "quick", "freeze"])


if __name__ == "__main__":
    unittest.main()
