import math
import random
import unittest
from collections.abc import Callable

from party.core.commands import AXIS_MAX, AXIS_MIN, Command, Move, PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.core.services import Sound, services
from party.core.state import Outcome
from party.minigames.hockey.ai import (
    ARRIVED_DISTANCE,
    EASE_DISTANCE,
    GET_BEHIND,
    Cue,
    HockeyAI,
    LookAhead,
    Mode,
    OUTPUTS,
    TRANSITIONS,
    next_mode,
    step,
)
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_RADIUS,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    PUCK_RESTITUTION,
    SERVE_INSET,
    HockeySimulation,
    Paddle,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from party.physics.world import PhysicsWorld
from tests.doubles import RecordingAudio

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
NO_EVENTS: HockeyEvent = HockeyEvent(0)
RIVAL_OFF_CENTRE: float = 40.0  # world units the rival stands above or below the middle of its goal
# Where a stopped puck waits in front of the AI's goal, from the goal line: deeper than the
# paddle's centre reaches (PADDLE_REACH), within reach but with no room behind it, and just enough.
MOUTH_DEPTHS: tuple[float, ...] = (20.0, 50.0, 80.0)
RALLY_SECONDS: float = 3.0  # long enough to clear the puck, or to put it in
RALLY_TICKS: int = round(RALLY_SECONDS * TICK_RATE)
RALLIES: int = 60  # per seat: 60 rallies of RALLY_TICKS are 10 800 ticks, the issue's 10 000 and more
RALLY_SEED: int = 2026  # any fixed seed: the same rallies on every run
RANDOM_HOLD_TICKS: tuple[int, int] = (5, 30)  # the random player keeps each stick this many ticks
GOAL_SIDE: tuple[float, float] = (-1.0, 1.0)  # per seat, the sign of x towards its own goal
# Rallies that ended in an own goal against a rival standing still, found by searching random
# starts. By a side wall: the puck near it and the paddle in front, on the wall side, where the
# shorter way round passes between the puck and the wall and the paddle does not fit.
BY_A_WALL: tuple[tuple[int, float, float, float, float], ...] = (  # seat, puck x and y, paddle x and y
    (0, 136.1, 65.5, 237.7, 58.7),
    (0, 136.1, 534.5, 237.7, 541.3),
    (1, 628.2, 540.5, 572.5, 526.3),
    (1, 628.2, 59.5, 572.5, 73.7),
)
# Sliding at the AI's goal slower than a shot, so it attacks the puck instead of waiting for it.
SLIDING_IN: tuple[tuple[int, float, float, float, float], ...] = (  # seat, puck x, y, vx and vy
    (0, 186.0, 233.0, -113.0, -48.0),
    (0, 113.0, 547.0, -115.0, 40.0),
    (1, 687.0, 547.0, 115.0, 40.0),
    (1, 458.0, 114.0, 109.0, 84.0),
    (0, 74.0, 451.0, -138.0, -95.0),
    (0, 75.0, 420.0, -130.0, -18.0),
    (1, 746.0, 314.0, 72.0, 81.0),
    (1, 721.0, 51.0, 129.0, 93.0),
    (0, 98.0, 496.0, -122.0, 24.0),  # these two only without looking ahead (LEAD_SECONDS at 0)
    (1, 739.0, 338.0, 139.0, -35.0),
)
# Also sliding at the goal, but on into the strip deeper than the paddle reaches, right beside it:
# a paddle that waited there, because the way home passed near the puck, was in the puck's way.
SLIDING_OUT_OF_REACH: tuple[tuple[int, float, float, float, float], ...] = (  # as in SLIDING_IN
    (0, 45.0, 212.0, -45.0, 35.0),
    (0, 51.0, 385.0, -71.0, -57.0),
    (1, 742.0, 245.0, 105.0, 87.0),
    (1, 757.0, 269.0, 51.0, 77.0),
)
# The paddle between the puck and the centre line, where it ends up after a strike: the way round
# looked blocked on both sides there, and the paddle went home straight through the puck.
BY_THE_CENTRE_LINE: tuple[tuple[int, float, float, float, float], ...] = (  # as in BY_A_WALL
    (1, 488.0, 288.0, 438.0, 286.0),
    (0, 312.0, 288.0, 362.0, 286.0),
)
# By a side wall and the centre line at once: the shorter way round passes between the puck and the
# wall, the longer one beyond the centre line, where the paddle cannot go.
CORNERED: tuple[tuple[int, float, float, float, float], ...] = (  # as in BY_A_WALL
    (0, 332.5, 513.4, 366.2, 552.4),
    (1, 466.7, 74.6, 441.7, 34.1),
)
# Stopped against a side wall, so close that the paddle's centre cannot get level with the puck's
# (issue #58): the spot behind it, as seen from either post, is beyond the wall.
AGAINST_A_SIDE_WALL: tuple[tuple[int, float, float], ...] = (  # seat, puck x and y
    (0, 263.0, 584.0),
    (0, 263.0, 16.0),
    (1, 537.0, 584.0),
    (1, 537.0, 16.0),
)
# A shot that has already gone past the AI's paddle, with the paddle behind it (issue #58).
PAST_THE_PADDLE: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # seat, puck, paddle
    (1, PuckState(650.0, 300.0, 200.0, 0.0), (600.0, 300.0)),
    (0, PuckState(150.0, 300.0, -200.0, 0.0), (200.0, 300.0)),
)
# A shot coming down at the goal at an angle, with the paddle still in front of it and a touch to
# one side: the paddle stepped aside, as if the shot had gone past it, and let it in (issue #58,
# found in a whole match, seed 17).
IN_FRONT_OF_AN_ANGLED_SHOT: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # as below
    (1, PuckState(673.0, 145.0, 196.0, 199.0), (699.0, 187.0)),
    (0, PuckState(127.0, 145.0, -196.0, 199.0), (101.0, 187.0)),
)
# The line from the puck to the free post crosses the foot of the L, and the shot came back into
# the AI's own goal (issue #58).
OBSTACLE_IN_THE_WAY: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # as in PAST_THE_PADDLE
    (1, PuckState(419.2, 92.9, -6.7, -226.8), (701.9, 443.2)),
)


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y)
    paddles = (other, paddle) if seat == 1 else (paddle, other)
    return HockeyState(
        0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(ARENA_WIDTH / 2, puck_y, 0.0, 0.0), paddles
    )


def _right_paddle(y: float = CENTRE_Y, x: float = RIGHT_GUARD_X) -> PaddleState:
    return PaddleState(x, y)


def _moving(x: float, y: float, vx: float, vy: float, paddle: PaddleState | None = None) -> HockeyState:
    """The puck anywhere, moving; the right seat's paddle as given, or on its spot."""
    paddles = (PaddleState(LEFT_GUARD_X, CENTRE_Y), paddle or _right_paddle())
    return HockeyState(0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(x, y, vx, vy), paddles)


def _for_seat(seat: int, x: float) -> float:
    """An x written for the right seat, mirrored onto the left half for seat 0. The same mirror
    takes it back."""
    return ARENA_WIDTH / 2 + GOAL_SIDE[seat] * (x - ARENA_WIDTH / 2)


def _facing_rival(
    x: float, y: float, vx: float, vy: float, rival_y: float, events: HockeyEvent = NO_EVENTS,
    seat: int = 1,
) -> HockeyState:
    """The puck anywhere, moving; the AI's paddle on its spot, and the rival's on its own guard
    line at `rival_y`. The puck's x and vx are written for the right seat, and mirrored for seat 0."""
    ai_paddle = PaddleState(_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y)
    rival = PaddleState(_for_seat(seat, LEFT_GUARD_X), rival_y)
    paddles = (rival, ai_paddle) if seat == 1 else (ai_paddle, rival)
    puck = PuckState(_for_seat(seat, x), y, GOAL_SIDE[seat] * vx, vy)
    return HockeyState(0, events, (0, 0), Outcome.PLAYING, puck, paddles)


def _placed(seat: int, puck: PuckState, paddle: tuple[float, float]) -> HockeyState:
    """The puck as given, the AI's paddle at `paddle`, and the rival's on its spot."""
    ai_paddle = PaddleState(paddle[0], paddle[1])
    rival = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y)
    paddles = (rival, ai_paddle) if seat == 1 else (ai_paddle, rival)
    return HockeyState(0, NO_EVENTS, (0, 0), Outcome.PLAYING, puck, paddles)


def _first_push(
    state: HockeyState, seat: int, target: tuple[float, float]
) -> tuple[float, float] | None:
    """Which way the AI's paddle, going straight from where it is to `target`, pushes the puck on
    the first touch: along the line between the two centres, from the paddle's to the puck's. None
    if that way never touches the puck."""
    paddle, puck = state.paddles[seat], state.puck
    dx, dy = target[0] - paddle.x, target[1] - paddle.y
    fx, fy = paddle.x - puck.x, paddle.y - puck.y
    a, b = dx * dx + dy * dy, 2 * (fx * dx + fy * dy)
    discriminant = b * b - 4 * a * (fx * fx + fy * fy - (PUCK_RADIUS + PADDLE_RADIUS) ** 2)
    if discriminant < 0:
        return None
    along = (-b - math.sqrt(discriminant)) / (2 * a)  # the first of the two touches on the line
    if not 0.0 <= along <= 1.0:
        return None
    return puck.x - (paddle.x + along * dx), puck.y - (paddle.y + along * dy)


def _closest_approach(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    """How near a straight way from `start` to `end` comes to `point`; a way of no length is just
    its start."""
    (px, py), (ax, ay), (bx, by) = point, start, end
    dx, dy = bx - ax, by - ay
    squared = dx * dx + dy * dy
    along = 0.0 if squared == 0.0 else min(max(((px - ax) * dx + (py - ay) * dy) / squared, 0.0), 1.0)
    return math.hypot(ax + along * dx - px, ay + along * dy - py)


class CountingLookAhead(LookAhead):
    """The real look ahead, counting how often it runs."""

    __slots__ = ("looks",)

    def __init__(self) -> None:
        super().__init__()
        self.looks: int = 0

    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        self.looks += 1
        return super().crossing_y(puck, line_x, toward)


class RallySimulation(HockeySimulation):
    """The real match with openings for the tests: put the puck and a paddle where a rally starts,
    and say whose paddle touched the puck last, to tell an own goal from the rival's goal."""

    def place_puck(self, puck: PuckState) -> None:
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy

    def place_paddle(self, seat: int, x: float, y: float) -> None:
        body = self._paddles[seat].body
        body.x, body.y = x, y

    @property
    def last_hitter(self) -> int | None:
        return self._hitter


type Rival = Callable[[int, PlayerIntent], None]  # moves the other stick, once a tick


class RandomPlayer:
    """A player at random: a random stick, kept for a random few ticks, then another, given with
    the same Move commands as the keyboard."""

    __slots__ = ("_rng", "_hold")

    def __init__(self, rng: random.Random) -> None:
        self._rng: random.Random = rng
        self._hold: int = 0  # ticks left on the current stick

    def __call__(self, tick: int, intent: PlayerIntent) -> None:
        if self._hold <= 0:
            rng = self._rng
            Move(tick, rng.uniform(AXIS_MIN, AXIS_MAX), rng.uniform(AXIS_MIN, AXIS_MAX)).execute(intent)
            self._hold = rng.randint(*RANDOM_HOLD_TICKS)
        self._hold -= 1


def _stands_still(_tick: int, _intent: PlayerIntent) -> None:
    """A rival that never touches its stick: it waits on its spot, in the middle of its goal."""


def _at_rest(x: float, y: float) -> PuckState:
    return PuckState(x, y, 0.0, 0.0)


def _rally(
    seat: int, puck: PuckState, rival: Rival, paddle: tuple[float, float] | None = None
) -> tuple[int | None, int | None]:
    """One rally on the real match: the AI in `seat`, `rival` on the other stick, the puck as given
    and the AI's paddle at `paddle`, or on its spot, until a goal or RALLY_TICKS. Returns the seat
    that scored, or None, and the seat whose paddle touched the puck last, or None."""
    game = RallySimulation()
    game.place_puck(puck)
    if paddle is not None:
        game.place_paddle(seat, *paddle)
    ai, intents = HockeyAI(seat), (PlayerIntent(), PlayerIntent())
    state = game.initial_state()
    for tick in range(1, RALLY_TICKS + 1):
        for command in ai.poll(tick, state):
            command.execute(intents[seat])
        rival(tick, intents[1 - seat])
        score_before = state.score
        state = game.update(tick, intents, DT)
        if state.events & HockeyEvent.GOAL:
            return (0 if state.score[0] > score_before[0] else 1), game.last_hitter
    return None, game.last_hitter


def _own_goal(seat: int, scored: int | None, last_hitter: int | None) -> bool:
    """A goal in `seat`'s own goal, off its own paddle."""
    return scored == 1 - seat and last_hitter == seat


def _spot_clear_of(
    paddle: PaddleState, low_x: float, high_x: float, rng: random.Random
) -> tuple[float, float]:
    """A random spot for the puck between low_x and high_x, at any height, not touching `paddle`."""
    while True:
        x, y = rng.uniform(low_x, high_x), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if math.hypot(x - paddle.x, y - paddle.y) > PUCK_RADIUS + PADDLE_RADIUS:
            return x, y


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


class MealyOutputTest(unittest.TestCase):
    """The FSM's sounds (#42): an output on some transitions, which depends on the mode and on the
    cue, as in a Mealy machine (P5 pp.14-15)."""

    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after

    def test_each_output_of_the_table_sits_on_a_transition(self) -> None:
        outputs = {
            (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
            (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
            (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
            (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
        }
        self.assertEqual(OUTPUTS, outputs)
        for (mode, cue), sound in outputs.items():
            with self.subTest(mode=mode, cue=cue):
                self.assertNotEqual(next_mode(mode, [cue]), mode)  # never on a self-loop
                self.assertEqual(step(mode, [cue]), (TRANSITIONS[(mode, cue)], sound))

    def test_without_a_rule_the_mode_stays_and_says_nothing(self) -> None:
        self.assertEqual(step(Mode.ATTACK, [Cue.AT_HOME]), (Mode.ATTACK, None))
        self.assertEqual(step(Mode.DEFEND, [Cue.PUCK_COMING]), (Mode.DEFEND, None))  # the self-loop

    def test_going_for_the_puck_sounds_once(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertEqual(self.audio.played, [Sound.AI_ATTACK])

    def test_defend_entered_from_recover_sounds_only_when_a_shot_sends_it(self) -> None:
        """The same mode, entered by two cues: at home it is silent, from a shot it is the alarm. A
        Moore machine, whose output depends on the mode alone, could not tell the two apart."""
        home = _moving(300.0, CENTRE_Y, -500.0, 0.0)  # the paddle back on its spot, the puck far away
        shot = _moving(450.0, CENTRE_Y, 500.0, 0.0, _right_paddle(x=560.0))  # a shot, the paddle not yet home
        for last, alarm in ((home, False), (shot, True)):
            with self.subTest(alarm=alarm):
                ai = HockeyAI(1)
                ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))  # attack
                ai.poll(2, _moving(520.0, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))  # recover
                self.audio.played.clear()
                ai.poll(3, last)
                self.assertIs(ai.mode, Mode.DEFEND)
                self.assertEqual(self.audio.played, [Sound.AI_ALARM] if alarm else [])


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

    def test_a_puck_drifting_in_its_half_is_shot_at_the_free_post(self) -> None:
        """The free post is the one away from the rival's paddle: with the rival above the middle
        of its goal, the paddle's way first touches the puck where the hit pushes it towards the
        rival's goal and down, and the other way round. The stick points straight at the target."""
        cases = ((CENTRE_Y - RIVAL_OFF_CENTRE, True), (CENTRE_Y + RIVAL_OFF_CENTRE, False))
        for seat in range(PLAYERS):
            for rival_y, shoots_low in cases:
                with self.subTest(seat=seat, rival_y=rival_y):
                    ai = HockeyAI(seat)
                    state = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, rival_y, seat=seat)
                    commands = list(ai.poll(1, state))
                    self.assertIs(ai.mode, Mode.ATTACK)
                    push = _first_push(state, seat, ai.target)
                    assert push is not None
                    self.assertLess(push[0] * GOAL_SIDE[seat], 0.0)  # at the rival's goal
                    self.assertEqual(push[1] > 0.0, shoots_low)  # y grows downwards
                    self.assertEqual(len(commands), 1)
                    move, paddle = commands[0], state.paddles[seat]
                    assert isinstance(move, Move)
                    aim = math.atan2(ai.target[1] - paddle.y, ai.target[0] - paddle.x)
                    self.assertAlmostEqual(math.atan2(move.y, move.x), aim)

    def test_from_the_wrong_side_it_goes_round_the_puck_first(self) -> None:
        """Between the puck and the rival's goal, the straight line to behind the puck runs through
        it and pushes it at its own goal: the paddle aims beside the puck instead, on a way that
        does not touch it."""
        ai = HockeyAI(1)
        paddle = _right_paddle(x=600.0)
        ai.poll(1, _moving(650.0, CENTRE_Y, SLOW, 0.0, paddle))
        self.assertIs(ai.mode, Mode.ATTACK)
        clear_of_the_puck = PUCK_RADIUS + PADDLE_RADIUS
        self.assertGreaterEqual(abs(ai.target[1] - CENTRE_Y), clear_of_the_puck)
        way = _closest_approach((650.0, CENTRE_Y), (paddle.x, paddle.y), ai.target)
        self.assertGreaterEqual(way, clear_of_the_puck)

    def test_while_the_puck_goes_away_in_its_half_it_keeps_recovering(self) -> None:
        """Just after a hit the puck is still in this half. An attack started again would end on
        the next tick, as the puck goes away, and the stick would flip on every tick."""
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        for tick, x in enumerate((520.0, 512.0, 504.0), start=2):
            ai.poll(tick, _moving(x, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))
            self.assertIs(ai.mode, Mode.RECOVER)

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
        paddle = PaddleState(LEFT_GUARD_X + EASE_DISTANCE / 2, CENTRE_Y)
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


class HockeyAIAttackTest(unittest.TestCase):
    def test_the_post_holds_until_a_hit_or_a_bounce(self) -> None:
        """Chosen again on every tick, the post would flip while the two are about even, and the
        paddle would shake in front of the puck."""
        above, below = CENTRE_Y - RIVAL_OFF_CENTRE, CENTRE_Y + RIVAL_OFF_CENTRE
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                ai.poll(1, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, above, seat=seat))
                aimed = ai.target
                ai.poll(2, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, seat=seat))
                self.assertEqual(ai.target, aimed)
                bounced = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, HockeyEvent.PUCK_HIT_WALL, seat)
                ai.poll(3, bounced)
                push = _first_push(bounced, seat, ai.target)
                assert push is not None
                self.assertLess(push[1], 0.0)  # chosen again: now the high post

    def test_a_serve_chooses_the_post_again(self) -> None:
        """A serve puts the puck somewhere else in one jump, as a hit or a bounce sends it another
        way: the post chosen before it no longer says where the free side is."""
        above, below = CENTRE_Y - RIVAL_OFF_CENTRE, CENTRE_Y + RIVAL_OFF_CENTRE
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                ai.poll(1, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, above, seat=seat))
                served = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, HockeyEvent.SERVE, seat)
                ai.poll(2, served)
                self.assertIs(ai.mode, Mode.ATTACK)  # the same mode: only the event says to look again
                push = _first_push(served, seat, ai.target)
                assert push is not None
                self.assertLess(push[1], 0.0)  # the high post, away from the rival now below

    def test_a_puck_deeper_than_its_paddle_reaches_is_left_alone(self) -> None:
        """Past the deepest spot the paddle's centre reaches, a touch can only come from in front
        and push the puck into its own goal: the paddle goes back to its spot instead."""
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                deep_x = ARENA_WIDTH - PADDLE_REACH / 2
                ai.poll(1, _facing_rival(deep_x, CENTRE_Y, SLOW, 0.0, CENTRE_Y, seat=seat))
                self.assertIs(ai.mode, Mode.ATTACK)
                self.assertEqual(ai.target, (_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y))

    def test_with_the_puck_on_its_way_home_it_waits_where_it_is(self) -> None:
        """A puck too deep to play, and the straight way home brushing past it: that touch would
        push it in, so the paddle stays put. Stopped there, the puck is served again in 3 s."""
        state = _placed(1, PuckState(775.0, 290.0, 0.0, 0.0), (769.0, 245.0))
        ai = HockeyAI(1)
        ai.poll(1, state)
        paddle = state.paddles[1]
        way = _closest_approach((775.0, 290.0), (paddle.x, paddle.y), ai.target)
        self.assertGreaterEqual(way, PUCK_RADIUS + PADDLE_RADIUS)

    def test_by_a_side_wall_it_aims_round_the_side_with_room(self) -> None:
        """The shorter way round passes between the puck and the wall: the paddle takes the other
        side, towards the middle of the arena, rather than give up and go home."""
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_A_WALL:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                ai = HockeyAI(seat)
                ai.poll(1, _placed(seat, _at_rest(puck_x, puck_y), (paddle_x, paddle_y)))
                self.assertNotEqual(ai.target, (_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y))
                self.assertGreater((ai.target[1] - puck_y) * (CENTRE_Y - puck_y), 0.0)

    def test_between_the_puck_and_the_centre_line_it_goes_round(self) -> None:
        """Where a strike often leaves the paddle, the way round has room: the paddle goes round,
        rather than wait by the puck until the serve, which would keep it out of the goal too."""
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_THE_CENTRE_LINE:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                ai = HockeyAI(seat)
                ai.poll(1, _placed(seat, _at_rest(puck_x, puck_y), (paddle_x, paddle_y)))
                self.assertNotEqual(ai.target, (paddle_x, paddle_y))  # not waiting by the puck
                self.assertNotEqual(ai.target, (_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y))  # nor home

    def test_a_puck_by_its_back_wall_is_played(self) -> None:
        """Pressed against its back wall, the paddle is still behind the puck, so the way round
        may run into that wall; counted as no room, the paddle would leave the puck there."""
        ai = HockeyAI(1)
        ai.poll(1, _placed(1, _at_rest(750.0, CENTRE_Y), (RIGHT_GUARD_X, CENTRE_Y)))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertNotEqual(ai.target, (RIGHT_GUARD_X, CENTRE_Y))

    def test_behind_the_puck_but_off_the_shot_line_it_lines_up_first(self) -> None:
        """45 degrees off the shot line, a hit would send the puck well wide of the post: the
        paddle goes to the lined-up spot first, GET_BEHIND behind the puck, on a way that does not
        touch the puck. A strike, or a way round, would aim elsewhere."""
        side = 60.0 / math.sqrt(2.0)  # 60 from the puck, 45 degrees round from straight behind it
        state = _moving(550.0, CENTRE_Y, 0.0, 0.0, _right_paddle(y=CENTRE_Y + side, x=550.0 + side))
        ai = HockeyAI(1)
        ai.poll(1, state)
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertAlmostEqual(math.dist(ai.target, (550.0, CENTRE_Y)), GET_BEHIND)
        self.assertGreater(ai.target[0], 550.0)  # behind the puck, away from the rival's goal
        self.assertIsNone(_first_push(state, 1, ai.target))


class HockeyAIRallyTest(unittest.TestCase):
    """The AI on the real match, physics and all, from a puck put down at rest."""

    def test_a_puck_stopped_in_front_of_its_goal_is_never_pushed_in(self) -> None:
        """Between the guard line and the goal the paddle has to get round the puck to play it."""
        for seat in range(PLAYERS):
            for depth in MOUTH_DEPTHS:
                with self.subTest(seat=seat, depth=depth):
                    x = depth if seat == 0 else ARENA_WIDTH - depth
                    scored, _ = _rally(seat, _at_rest(x, CENTRE_Y), _stands_still)
                    self.assertNotEqual(scored, 1 - seat)

    def test_by_a_side_wall_it_goes_round_the_side_with_room(self) -> None:
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_A_WALL:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_between_the_puck_and_the_centre_line_it_does_not_push_the_puck_back(self) -> None:
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_THE_CENTRE_LINE:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_with_no_way_round_it_leaves_the_puck_alone(self) -> None:
        """Neither way round has room: going round past the centre line, the paddle stuck on the
        line would push the puck into its own goal."""
        for seat, puck_x, puck_y, paddle_x, paddle_y in CORNERED:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_puck_sliding_at_its_goal_is_not_pushed_in(self) -> None:
        """The puck moves while the paddle goes round it, so the way round is planned around
        where the puck is about to be."""
        for seat, x, y, vx, vy in SLIDING_IN:
            with self.subTest(seat=seat, puck=(x, y, vx, vy)):
                scored, last_hitter = _rally(seat, PuckState(x, y, vx, vy), _stands_still)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_it_gets_out_of_the_way_of_a_puck_sliding_out_of_its_reach(self) -> None:
        """Deeper than the paddle reaches, any touch pushes the puck towards the goal, so the
        paddle has to keep off it, and a sliding puck can run into a paddle that stands still."""
        for seat, x, y, vx, vy in SLIDING_OUT_OF_REACH:
            with self.subTest(seat=seat, puck=(x, y, vx, vy)):
                scored, last_hitter = _rally(seat, PuckState(x, y, vx, vy), _stands_still)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_puck_against_a_side_wall_is_played_along_it(self) -> None:
        """The paddle cannot get behind the puck as seen from a post, so it plays the puck from as
        far behind as it reaches, along the wall, instead of waiting beside it until the serve."""
        for seat, x, y in AGAINST_A_SIDE_WALL:
            with self.subTest(seat=seat, puck=(x, y)):
                scored, last_hitter = _rally(seat, _at_rest(x, y), _stands_still)
                self.assertEqual(last_hitter, seat)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_shot_past_its_paddle_is_not_pushed_in(self) -> None:
        """Chasing the shot to the guard line from behind, the paddle caught it up and pushed it in."""
        for seat, puck, paddle in PAST_THE_PADDLE:
            with self.subTest(seat=seat, puck=puck):
                scored, last_hitter = _rally(seat, puck, _stands_still, paddle)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_shot_it_is_still_in_front_of_is_met(self) -> None:
        """Not yet past the paddle, the shot is met where it crosses the guard line, as before."""
        for seat, puck, paddle in IN_FRONT_OF_AN_ANGLED_SHOT:
            with self.subTest(seat=seat, puck=puck):
                scored, _ = _rally(seat, puck, _stands_still, paddle)
                self.assertNotEqual(scored, 1 - seat)

    def test_it_does_not_shoot_into_an_obstacle(self) -> None:
        for seat, puck, paddle in OBSTACLE_IN_THE_WAY:
            with self.subTest(seat=seat, puck=puck):
                scored, last_hitter = _rally(seat, puck, _stands_still, paddle)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_from_its_serve_spot_it_scores_past_a_rival_standing_still(self) -> None:
        """A rival that does not move waits in the middle of its goal, where a shot at the middle
        always hits it."""
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                x = SERVE_INSET if seat == 0 else ARENA_WIDTH - SERVE_INSET
                scored, _ = _rally(seat, _at_rest(x, CENTRE_Y), _stands_still)
                self.assertEqual(scored, seat)

    def test_against_a_random_player_it_scores_no_own_goal_in_10_800_ticks(self) -> None:
        """RALLIES rallies per seat, each from a puck at rest between the guard line and the goal
        line. Whole matches against a random player would not do: there the puck hardly ever stops
        behind the AI, and in 20 of them, 200 000 ticks, the AI that went through the puck scored
        one own goal."""
        rng = random.Random(RALLY_SEED)
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                guard_x = LEFT_GUARD_X if seat == 0 else RIGHT_GUARD_X
                low_x, high_x = (PUCK_RADIUS, guard_x) if seat == 0 else (guard_x, ARENA_WIDTH - PUCK_RADIUS)
                own_goals = 0
                for _ in range(RALLIES):
                    x, y = _spot_clear_of(PaddleState(guard_x, CENTRE_Y), low_x, high_x, rng)
                    if _own_goal(seat, *_rally(seat, _at_rest(x, y), RandomPlayer(rng))):
                        own_goals += 1
                self.assertEqual(own_goals, 0)


if __name__ == "__main__":
    unittest.main()
