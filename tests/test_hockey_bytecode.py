import unittest
from typing import Any

from party.minigames.hockey.bytecode import Op, assemble, run

BOOST: list[Any] = ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
SLOW_RIVAL: list[Any] = ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]


class RecordingTarget:
    """Stands in for the hockey match: answers the queries and writes down the changes."""

    def __init__(self) -> None:
        self.velocity: tuple[float, float] = (100.0, -40.0)
        self.paddle_speeds: list[tuple[int, float, float]] = []

    def puck_vx(self) -> float:
        return self.velocity[0]

    def puck_vy(self) -> float:
        return self.velocity[1]

    def set_puck_velocity(self, vx: float, vy: float) -> None:
        self.velocity = (vx, vy)

    def hitter(self) -> int:
        return 0

    def rival(self) -> int:
        return 1

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None:
        self.paddle_speeds.append((player, scale, seconds))


class AssembleTest(unittest.TestCase):
    def test_names_become_codes_and_literals_follow_push(self) -> None:
        code = assemble(["HITTER", ["PUSH", 1.5], ["PUSH", 5], "SET_PADDLE_SPEED"])
        self.assertEqual(code, (Op.HITTER, Op.PUSH, 1.5, Op.PUSH, 5.0, Op.SET_PADDLE_SPEED))

    def test_programs_that_would_go_wrong_are_refused_when_they_load(self) -> None:
        bad = {
            "unknown instruction": ["JUMP"],
            "push without a number": ["PUSH"],
            "number on an instruction that takes none": [["MUL", 2]],
            "stack runs dry": [["PUSH", 2], "MUL"],
            "values left over": [["PUSH", 2]],
        }
        for name, source in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                assemble(source)


class RunTest(unittest.TestCase):
    def test_a_program_reads_the_puck_and_writes_it_back(self) -> None:
        target = RecordingTarget()
        run(assemble(BOOST), target)
        self.assertEqual(target.velocity, (150.0, -60.0))

    def test_a_program_can_aim_at_the_rival_paddle(self) -> None:
        target = RecordingTarget()
        run(assemble(SLOW_RIVAL), target)
        self.assertEqual(target.paddle_speeds, [(1, 0.25, 3.0)])


if __name__ == "__main__":
    unittest.main()
