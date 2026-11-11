import unittest

from party.core.commands import Command, Move, PlayerIntent
from party.core.loop import TICK_RATE
from party.core.state import Outcome
from party.minigames.hockey.ai import (
    ARRIVED_DISTANCE,
    EASE_DISTANCE,
    Cue,
    HockeyAI,
    LookAhead,
    Mode,
    next_mode,
)
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    PUCK_RESTITUTION,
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
CROSSING_TOLERANCE: float = 10.0  # world units: the look ahead stops on the first step past the line
SLOW: float = 20.0  # world units per second: a puck drifting, neither a shot nor gone


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y, 0.0)
    paddles = (other, paddle) if seat == 1 else (paddle, other)
    return HockeyState(
        0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(ARENA_WIDTH / 2, puck_y, 0.0, 0.0), paddles
    )


def _right_paddle(y: float = CENTRE_Y, x: float = RIGHT_GUARD_X) -> PaddleState:
    return PaddleState(x, y, 0.0)


def _moving(x: float, y: float, vx: float, vy: float, paddle: PaddleState | None = None) -> HockeyState:
    """The puck anywhere, moving; the right seat's paddle as given, or on its spot."""
    paddles = (PaddleState(LEFT_GUARD_X, CENTRE_Y, 0.0), paddle or _right_paddle())
    return HockeyState(0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(x, y, vx, vy), paddles)


class CountingLookAhead(LookAhead):
    """The real look ahead, counting how often it runs."""

    __slots__ = ("looks",)

    def __init__(self) -> None:
        super().__init__()
        self.looks: int = 0

    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        self.looks += 1
        return super().crossing_y(puck, line_x, toward)


class TransitionTableTest(unittest.TestCase):
    def test_each_rule_of_the_table(self) -> None:
        rules = {
            (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
            (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
            (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
            (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
        }
        for (mode, cue), expected in rules.items():
            with self.subTest(mode=mode, cue=cue):
                self.assertIs(next_mode(mode, [cue]), expected)

    def test_without_a_rule_the_mode_stays(self) -> None:
        self.assertIs(next_mode(Mode.DEFEND, [Cue.PUCK_AWAY, Cue.AT_HOME]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.ATTACK, []), Mode.ATTACK)

    def test_the_first_cue_with_a_rule_wins(self) -> None:
        self.assertIs(next_mode(Mode.ATTACK, [Cue.PUCK_COMING, Cue.PUCK_AWAY]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.RECOVER, [Cue.PUCK_AWAY, Cue.AT_HOME]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.DEFEND, [Cue.PUCK_COMING, Cue.PUCK_IN_REACH]), Mode.DEFEND)


class HockeyAIModesTest(unittest.TestCase):
    def test_a_shot_is_met_where_it_will_cross_the_guard_line(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(450.0, 300.0, 400.0, -300.0))  # a straight line: friction only slows it
        crossing = 300.0 - (RIGHT_GUARD_X - 450.0) * 300.0 / 400.0
        self.assertIs(ai.mode, Mode.DEFEND)
        self.assertEqual(ai.target[0], RIGHT_GUARD_X)
        self.assertAlmostEqual(ai.target[1], crossing, delta=CROSSING_TOLERANCE)

    def test_a_shot_off_the_wall_is_met_after_the_bounce(self) -> None:
        """The look ahead runs the physics, so it sees the bounce off the top wall; a straight line
        from the puck would aim above the arena."""
        ai = HockeyAI(1)
        ai.poll(1, _moving(450.0, 100.0, 300.0, -400.0))
        wall_x = 450.0 + (100.0 - PUCK_RADIUS) * 300.0 / 400.0  # where it reaches the top wall
        after_bounce = PUCK_RADIUS + (RIGHT_GUARD_X - wall_x) * 400.0 * PUCK_RESTITUTION / 300.0
        self.assertAlmostEqual(ai.target[1], after_bounce, delta=CROSSING_TOLERANCE)

    def test_it_looks_ahead_once_per_shot_even_when_the_shot_falls_short(self) -> None:
        """A puck crawling towards the goal does not reach the line within the look ahead; that answer
        is kept too, instead of running the physics again on every tick."""
        look_ahead = CountingLookAhead()
        ai = HockeyAI(1, look_ahead)
        crawling = _moving(200.0, CENTRE_Y, SLOW, 0.0)  # in the rival's half: defend, not attack
        for tick in range(1, 4):
            ai.poll(tick, crawling)
        self.assertEqual(look_ahead.looks, 1)

    def test_a_puck_drifting_in_its_half_is_attacked_through_its_middle(self) -> None:
        ai = HockeyAI(1)
        commands = list(ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0)))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertLess(ai.target[0], 550.0)  # past the puck, on the rival's side
        self.assertEqual(commands, [Move(1, -1.0, 0.0)])

    def test_from_the_wrong_side_it_first_gets_behind_the_puck(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(650.0, CENTRE_Y, SLOW, 0.0, _right_paddle(x=600.0)))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertGreater(ai.target[0], 650.0)  # behind the puck, on its own side

    def test_after_the_hit_it_recovers_then_defends_at_home(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(520.0, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))
        self.assertIs(ai.mode, Mode.RECOVER)
        self.assertEqual(ai.target, (RIGHT_GUARD_X, CENTRE_Y))
        ai.poll(3, _moving(300.0, CENTRE_Y, -500.0, 0.0))
        self.assertIs(ai.mode, Mode.DEFEND)

    def test_a_shot_at_its_goal_stops_an_attack(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(560.0, CENTRE_Y, 500.0, 0.0))
        self.assertIs(ai.mode, Mode.DEFEND)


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
        """The same steps as HockeySimulation._play, on one paddle that starts away from its spot.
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
