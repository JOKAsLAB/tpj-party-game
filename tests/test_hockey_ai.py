import unittest

from party.core.commands import Command, Move, PlayerIntent
from party.core.loop import TICK_RATE
from party.minigames.hockey.ai import ARRIVED_DISTANCE, EASE_DISTANCE, HockeyAI
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_REACH,
    PADDLE_START_INSET,
    Paddle,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from party.physics.world import PhysicsWorld

DT: float = 1 / TICK_RATE
LEFT_GUARD_X: float = PADDLE_START_INSET
RIGHT_GUARD_X: float = ARENA_WIDTH - PADDLE_START_INSET
CENTRE_Y: float = ARENA_HEIGHT / 2
FAR: float = 200.0  # well beyond EASE_DISTANCE
# Where the closed-loop test starts the paddle, above the puck: a whole number of full-speed ticks
# (FAR), a broken one, inside the ease zone, and closer than one tick at full speed.
START_DISTANCES: tuple[float, ...] = (FAR, FAR + 3.0, 15.0, 4.0)


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y, 0.0)
    paddles = (other, paddle) if seat == 1 else (paddle, other)
    return HockeyState(
        0, HockeyEvent(0), PuckState(ARENA_WIDTH / 2, puck_y, 0.0, 0.0), paddles, (0, 0)
    )


def _right_paddle(y: float = CENTRE_Y, x: float = RIGHT_GUARD_X) -> PaddleState:
    return PaddleState(x, y, 0.0)


class HockeyAITest(unittest.TestCase):
    def poll(self, ai: HockeyAI, tick: int, state: HockeyState) -> list[Command]:
        return list(ai.poll(tick, state))  # a copy: the AI reuses its list

    def test_on_its_spot_level_with_the_puck_it_gives_no_commands(self) -> None:
        self.assertEqual(self.poll(HockeyAI(1), 1, _state(CENTRE_Y, _right_paddle())), [])

    def test_far_from_the_puck_height_it_pushes_the_stick_all_the_way(self) -> None:
        self.assertEqual(
            self.poll(HockeyAI(1), 1, _state(CENTRE_Y - FAR, _right_paddle())), [Move(1, 0.0, -1.0)]
        )
        self.assertEqual(
            self.poll(HockeyAI(1), 1, _state(CENTRE_Y + FAR, _right_paddle())), [Move(1, 0.0, 1.0)]
        )

    def test_near_its_target_it_eases_off(self) -> None:
        state = _state(CENTRE_Y + EASE_DISTANCE / 2, _right_paddle())
        self.assertEqual(self.poll(HockeyAI(1), 1, state), [Move(1, 0.0, 0.5)])

    def test_it_sends_the_stick_only_when_it_changes(self) -> None:
        ai = HockeyAI(1)
        state = _state(CENTRE_Y - FAR, _right_paddle())
        self.poll(ai, 1, state)
        self.assertEqual(self.poll(ai, 2, state), [])

    def test_on_arrival_it_lets_go_of_the_stick(self) -> None:
        ai = HockeyAI(1)
        self.poll(ai, 1, _state(CENTRE_Y - FAR, _right_paddle()))
        arrived = _state(CENTRE_Y - FAR, _right_paddle(CENTRE_Y - FAR + ARRIVED_DISTANCE / 2))
        self.assertEqual(self.poll(ai, 2, arrived), [Move(2, 0.0, 0.0)])

    def test_pushed_off_its_line_it_goes_back(self) -> None:
        state = _state(CENTRE_Y, _right_paddle(x=RIGHT_GUARD_X - FAR))
        self.assertEqual(self.poll(HockeyAI(1), 1, state), [Move(1, 1.0, 0.0)])

    def test_the_left_seat_guards_the_left_goal(self) -> None:
        """Half the ease distance off its line, it pulls back with half the stick: both numbers come
        from its own paddle and its own line, not from the right seat's."""
        paddle = PaddleState(LEFT_GUARD_X + EASE_DISTANCE / 2, CENTRE_Y, 0.0)
        state = _state(CENTRE_Y, paddle, seat=0)
        self.assertEqual(self.poll(HockeyAI(0), 1, state), [Move(1, -0.5, 0.0)])

    def test_it_does_not_push_into_the_wall_after_a_puck_in_a_corner(self) -> None:
        corners = {"top": (0.0, PADDLE_REACH), "bottom": (ARENA_HEIGHT, ARENA_HEIGHT - PADDLE_REACH)}
        for wall, (puck_y, paddle_y) in corners.items():
            with self.subTest(wall=wall):
                state = _state(puck_y, _right_paddle(paddle_y))
                self.assertEqual(self.poll(HockeyAI(1), 1, state), [])

    def test_a_seat_that_does_not_exist_is_refused(self) -> None:
        for seat in (-1, 2):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                HockeyAI(seat)

    def test_with_the_real_paddle_it_reaches_the_puck_height_within_a_second_without_overshooting(
        self,
    ) -> None:
        """The same steps as HockeySimulation.update, on one paddle that starts away from its spot.
        FAR alone is not enough: it is a whole number of full-speed ticks, and a stick too strong
        for the paddle's speed would land on the target by chance instead of overshooting."""
        for distance in START_DISTANCES:
            with self.subTest(distance=distance):
                paddle = Paddle(RIGHT_GUARD_X, ARENA_WIDTH / 2, ARENA_WIDTH)
                paddle.body.y = CENTRE_Y - distance
                world = PhysicsWorld()
                world.add(paddle.body)
                ai, intent = HockeyAI(1), PlayerIntent()
                for tick in range(1, TICK_RATE + 1):
                    for command in ai.poll(tick, _state(CENTRE_Y, paddle.snapshot())):
                        command.execute(intent)
                    paddle.update(intent, DT)
                    world.step(DT)
                    paddle.confine()
                    self.assertLessEqual(paddle.body.y, CENTRE_Y)  # never past the puck's height
                self.assertLess(abs(paddle.body.y - CENTRE_Y), ARRIVED_DISTANCE)
                self.assertEqual(paddle.body.x, RIGHT_GUARD_X)
                self.assertEqual(intent, PlayerIntent())  # arrived: the stick is let go


if __name__ == "__main__":
    unittest.main()
