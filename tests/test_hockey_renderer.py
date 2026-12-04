import math
import unittest
from dataclasses import replace

import pygame

from party.core.loop import TICK_RATE
from party.core.services import Spark, services
from party.core.state import Outcome
from party.minigames.hockey.renderer import (
    BACKGROUND,
    GOAL_SHAKE_PERIOD,
    GOAL_SHAKE_PIXELS,
    GOAL_SHAKE_TICKS,
    GOAL_TEXT_COLOUR,
    PLAYER_COLOURS,
    PUCK_COLOUR,
    SERVE_RING_GAP,
    SERVE_RING_REACH,
    SERVE_RING_SECONDS,
    HockeyRenderer,
    goal_shake,
)
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    GOAL_TOP,
    GOALS_TO_WIN,
    PUCK_RADIUS,
    SERVE_INSET,
    HockeySimulation,
    serve_spot,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from tests.doubles import STUB_SPARK_COLOURS, STUB_SPARK_SIZES, StubImages

IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, ARENA_HEIGHT / 2, 0.0, 0.0)
MOUTH_Y: int = round(ARENA_HEIGHT / 2)  # the middle of a goal's mouth
BESIDE_MOUTH_Y: int = round(GOAL_TOP / 2)  # on the wall above a mouth
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour
LOW_IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, GOAL_TOP + 2 * PUCK_RADIUS, 0.0, 0.0)
SERVED_PUCK: PuckState = PuckState(SERVE_INSET, ARENA_HEIGHT / 2, 0.0, 0.0)  # where the left seat serves from
PAUSED_PADDLES: tuple[PaddleState, PaddleState] = (  # where the paddles stood when the goal went in
    PaddleState(300.0, 100.0), PaddleState(500.0, 500.0),
)
ON_THE_WAY: tuple[int, int] = (  # halfway from the goal to the serve: where sliding would show the puck
    round((LOW_IN_THE_LEFT_GOAL.x + SERVED_PUCK.x) / 2), round((LOW_IN_THE_LEFT_GOAL.y + SERVED_PUCK.y) / 2),
)
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks


def _frame(state: HockeyState) -> pygame.Surface:
    surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
    HockeyRenderer().draw(surface, state, state, 1.0)
    return surface


def _shows_goal_text(surface: pygame.Surface) -> bool:
    """Whether any pixel has the goal text's colour, which nothing else on the ice uses."""
    return pygame.mask.from_threshold(surface, GOAL_TEXT_COLOUR, EXACT).count() > 0


def _colour_at(surface: pygame.Surface, x: int, y: int) -> tuple[int, ...]:
    return tuple(surface.get_at((x, y)))[:3]


class HockeyRendererTest(unittest.TestCase):
    def test_each_goal_mouth_is_painted_on_its_edge_in_its_defenders_colour(self) -> None:
        surface = _frame(HockeySimulation().initial_state())
        self.assertEqual(_colour_at(surface, 0, MOUTH_Y), PLAYER_COLOURS[0])
        self.assertEqual(_colour_at(surface, int(ARENA_WIDTH) - 1, MOUTH_Y), PLAYER_COLOURS[1])
        self.assertEqual(_colour_at(surface, 0, BESIDE_MOUTH_Y), BACKGROUND)

    def test_the_goal_text_shows_while_the_puck_is_in_a_goal_and_the_match_goes_on(self) -> None:
        playing = HockeySimulation().initial_state()
        after_a_goal = replace(playing, puck=IN_THE_LEFT_GOAL, score=(0, 1))
        won = replace(after_a_goal, score=(0, GOALS_TO_WIN), outcome=Outcome.SEAT_1_WON)
        self.assertFalse(_shows_goal_text(_frame(playing)))
        self.assertTrue(_shows_goal_text(_frame(after_a_goal)))
        self.assertFalse(_shows_goal_text(_frame(won)))  # after the winning goal, the HUD says who won

    def test_on_a_serve_tick_the_bodies_are_drawn_where_they_are_not_on_the_way(self) -> None:
        start = HockeySimulation().initial_state()  # its paddles are where a serve puts them
        paused = replace(start, puck=LOW_IN_THE_LEFT_GOAL, paddles=PAUSED_PADDLES, score=(0, 1))
        served = replace(start, tick=1, events=HockeyEvent.SERVE, puck=SERVED_PUCK, score=(0, 1))
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        HockeyRenderer().draw(surface, paused, served, HALFWAY)
        self.assertEqual(_colour_at(surface, round(SERVED_PUCK.x), round(SERVED_PUCK.y)), PUCK_COLOUR)
        self.assertEqual(_colour_at(surface, *ON_THE_WAY), BACKGROUND)

    def test_a_serve_whose_tick_the_guest_lost_is_still_drawn_as_a_jump(self) -> None:
        start = HockeySimulation().initial_state()
        paused = replace(start, puck=LOW_IN_THE_LEFT_GOAL, paddles=PAUSED_PADDLES, score=(0, 1))
        after = replace(start, tick=2, puck=SERVED_PUCK, score=(0, 1))  # tick 1, with the SERVE bit, lost by UDP
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        HockeyRenderer().draw(surface, paused, after, HALFWAY)
        self.assertEqual(_colour_at(surface, round(SERVED_PUCK.x), round(SERVED_PUCK.y)), PUCK_COLOUR)
        self.assertEqual(_colour_at(surface, *ON_THE_WAY), BACKGROUND)


def _waiting(seat: int, tick: int) -> HockeyState:
    """A state of tick `tick` with the puck at rest on `seat`'s serve spot."""
    x, y = serve_spot(seat)
    return replace(HockeySimulation().initial_state(), tick=tick, puck=PuckState(x, y, 0.0, 0.0))


def _ring_pixels(surface: pygame.Surface, seat: int) -> int:
    """How many pixels around `seat`'s serve spot, out to the ring's reach, have that seat's colour.
    Its paddle stands where the match began, farther than that."""
    x, y = serve_spot(seat)
    reach = round(SERVE_RING_REACH) + 1
    around = surface.subsurface(pygame.Rect(round(x) - reach, round(y) - reach, 2 * reach, 2 * reach))
    return pygame.mask.from_threshold(around, PLAYER_COLOURS[seat], EXACT).count()


class ServeRingTest(unittest.TestCase):
    def test_a_puck_that_waits_for_a_serve_has_a_ring_in_the_servers_colour(self) -> None:
        for seat in (0, 1):
            with self.subTest(seat=seat):
                surface = _frame(_waiting(seat, 1))
                self.assertGreater(_ring_pixels(surface, seat), 0)
                self.assertEqual(_ring_pixels(surface, 1 - seat), 0)

    def test_a_puck_that_moves_or_waits_for_no_serve_has_no_ring(self) -> None:
        sliding = replace(_waiting(0, 1), puck=PuckState(*serve_spot(0), 30.0, 0.0))
        for state in (HockeySimulation().initial_state(), sliding):
            with self.subTest(puck=state.puck):
                self.assertEqual(_ring_pixels(_frame(state), 0), 0)

    def test_the_ring_starts_at_the_puck_then_spreads_and_starts_again(self) -> None:
        renderer = HockeyRenderer()
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        x, y = (round(value) for value in serve_spot(0))
        near = (x + round(PUCK_RADIUS + SERVE_RING_GAP) - 1, y)  # inside the ring's first, thickest line
        half_period = round(SERVE_RING_SECONDS * TICK_RATE / 2)
        start = 50  # the first tick the puck waits
        for tick, at_the_puck in ((start, True), (start + half_period, False), (start + 2 * half_period, True)):
            with self.subTest(ticks_waiting=tick - start):
                renderer.draw(surface, _waiting(0, tick), _waiting(0, tick), 0.0)
                self.assertEqual(_colour_at(surface, *near) == PLAYER_COLOURS[0], at_the_puck)

    def test_a_new_wait_starts_its_ring_at_the_puck_again(self) -> None:
        renderer = HockeyRenderer()
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        x, y = (round(value) for value in serve_spot(0))
        near = (x + round(PUCK_RADIUS + SERVE_RING_GAP) - 1, y)
        half_period = round(SERVE_RING_SECONDS * TICK_RATE / 2)
        renderer.draw(surface, _waiting(0, 1), _waiting(0, 1), 0.0)  # a wait that a hit ends
        moving = replace(_waiting(0, 2), puck=PuckState(*serve_spot(0), 30.0, 0.0))
        renderer.draw(surface, moving, moving, 0.0)
        later = _waiting(0, 2 + half_period)  # served again, half a period after the first wait began
        renderer.draw(surface, later, later, 0.0)
        self.assertEqual(_colour_at(surface, *near), PLAYER_COLOURS[0])


WINDOW: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
SPARK_AT: tuple[float, float] = (400.0, 150.0)  # a puck far from the paddles where the match begins
OTHER_SPARK_AT: tuple[float, float] = (400.0, 450.0)
INSIDE_BOTH: int = round(PUCK_RADIUS) + 6  # pixels right of the puck's centre: past the puck, in either spark
# Pixels right of the puck's centre, halfway between the two sparks' half sides: inside the
# paddle's spark and past the wall's.
ONLY_PADDLES: int = (STUB_SPARK_SIZES[Spark.WALL] + STUB_SPARK_SIZES[Spark.PADDLE]) // 4
PADDLE_HIT: HockeyEvent = HockeyEvent.PUCK_HIT_PADDLE
WALL_HIT: HockeyEvent = HockeyEvent.PUCK_HIT_WALL


def _at(tick: int, events: HockeyEvent = HockeyEvent(0), where: tuple[float, float] = SPARK_AT) -> HockeyState:
    """A state of tick `tick` with the puck at rest at `where`, which is no serve spot."""
    return replace(HockeySimulation().initial_state(), tick=tick, events=events, puck=PuckState(*where, 0.0, 0.0))


class SparkTest(unittest.TestCase):
    """The spark of each hit (ADR 0060), with the stub's pictures: each frame in a colour of its own,
    so a pixel says which frame is on."""

    def setUp(self) -> None:
        services.provide_images(StubImages(WINDOW))
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        self.renderer = HockeyRenderer()
        self.surface = pygame.Surface(WINDOW)
        self._draw(_at(1), _at(1))  # the first state drawn, with no hit

    def _draw(self, previous: HockeyState, current: HockeyState, alpha: float = 1.0) -> None:
        self.renderer.draw(self.surface, previous, current, alpha)

    def _frame(self, reach: int, where: tuple[float, float] = SPARK_AT) -> int | None:
        """The spark's frame `reach` pixels right of `where`, or None where no spark is."""
        colour = _colour_at(self.surface, round(where[0]) + reach, round(where[1]))
        return STUB_SPARK_COLOURS.index(colour) if colour in STUB_SPARK_COLOURS else None

    def test_a_hit_on_a_paddle_starts_a_spark_on_the_puck_and_under_it(self) -> None:
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        self.assertEqual(self._frame(INSIDE_BOTH), 0)
        self.assertEqual(_colour_at(self.surface, *(round(value) for value in SPARK_AT)), PUCK_COLOUR)

    def test_a_hit_on_a_wall_starts_the_smaller_spark_and_both_at_once_the_paddles(self) -> None:
        for events, at_the_paddles_reach in ((WALL_HIT, None), (PADDLE_HIT, 0), (PADDLE_HIT | WALL_HIT, 0)):
            with self.subTest(events=events):
                self.setUp()
                self._draw(_at(1), _at(2, events), 0.0)
                self.assertEqual(self._frame(INSIDE_BOTH), 0)
                self.assertEqual(self._frame(ONLY_PADDLES), at_the_paddles_reach)

    def test_the_frames_follow_the_games_time_with_alpha_and_the_spark_goes_after_the_last(self) -> None:
        # Hit on tick 2; a frame lasts 25 ms, 1.5 ticks at 60 ticks a second, so the frame drawn is
        # the ticks since the hit, divided by 1.5, rounded down; at 9 ticks the 6 frames are over.
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        for previous, alpha, frame in ((3, 0.2, 0), (3, 0.8, 1), (5, 0.5, 2), (9, 0.2, 4), (10, 0.0, 5), (11, 0.5, None)):
            with self.subTest(shown_tick=previous + alpha):
                self._draw(_at(previous), _at(previous + 1), alpha)
                self.assertEqual(self._frame(INSIDE_BOTH), frame)
        self._draw(_at(12), _at(13))
        self.assertIsNone(self._frame(INSIDE_BOTH))  # gone, not only hidden

    def test_a_contact_over_many_ticks_starts_one_spark_and_a_new_contact_another(self) -> None:
        for tick in range(2, 14):  # the bit on for 12 ticks: longer than a spark lasts
            self._draw(_at(tick - 1, PADDLE_HIT if tick > 2 else HockeyEvent(0)), _at(tick, PADDLE_HIT))
        self.assertIsNone(self._frame(INSIDE_BOTH))
        self._draw(_at(13, PADDLE_HIT), _at(14))
        self._draw(_at(14), _at(15, PADDLE_HIT), 0.0)
        self.assertEqual(self._frame(INSIDE_BOTH), 0)

    def test_many_frames_in_one_tick_start_one_spark_and_hold_it_still_in_a_pause(self) -> None:
        # A fast screen draws the same two states several times, with alpha growing; the pause draws
        # them again and again with alpha still. The spark starts once and its time stands still too.
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        self._draw(_at(2, PADDLE_HIT), _at(3), HALFWAY)
        frame = self._frame(INSIDE_BOTH)
        for _ in range(100):  # longer than a spark lasts, if each frame drawn counted
            self._draw(_at(2, PADDLE_HIT), _at(3), HALFWAY)
            self.assertEqual(self._frame(INSIDE_BOTH), frame)
        for tick in range(3, 12):  # the match goes on: the spark plays out and goes, and none starts again
            self._draw(_at(tick), _at(tick + 1))
        self.assertIsNone(self._frame(INSIDE_BOTH))

    def test_a_frame_of_two_ticks_misses_neither_hit(self) -> None:
        self._draw(_at(2, PADDLE_HIT, SPARK_AT), _at(3, WALL_HIT, OTHER_SPARK_AT), HALFWAY)
        self.assertEqual(self._frame(INSIDE_BOTH, SPARK_AT), 0)
        self.assertEqual(self._frame(INSIDE_BOTH, OTHER_SPARK_AT), 0)

    def test_a_new_match_takes_none_of_the_old_sparks(self) -> None:
        self._draw(_at(100), _at(101, PADDLE_HIT), 0.0)
        self._draw(_at(0), _at(1))
        self.assertIsNone(self._frame(INSIDE_BOTH))

    def test_with_no_pictures_a_hit_draws_what_it_drew_before(self) -> None:
        services.provide_images(None)
        frames: list[bytes] = []
        for events in (HockeyEvent(0), PADDLE_HIT):
            surface = pygame.Surface(WINDOW)
            HockeyRenderer().draw(surface, _at(1), _at(2, events), 0.0)
            frames.append(pygame.image.tobytes(surface, "RGB"))
        self.assertEqual(frames[0], frames[1])


IN_THE_RIGHT_GOAL: PuckState = PuckState(ARENA_WIDTH + 2 * PUCK_RADIUS, ARENA_HEIGHT / 2, 0.0, 0.0)
SCORED_INTO: tuple[PuckState, PuckState] = (IN_THE_RIGHT_GOAL, IN_THE_LEFT_GOAL)  # each seat scores in the other's goal
NO_GOALS: tuple[int, int] = (0, 0)
ONE_GOAL: tuple[tuple[int, int], tuple[int, int]] = ((1, 0), (0, 1))  # the score after each seat's first goal
BAND: int = int(GOAL_TOP)  # rows above the mouths, far above the goal text: they shake, and nothing still covers them
MOST_SHIFT: int = 2 * round(GOAL_SHAKE_PIXELS)  # pixels each way that `_shift` tries
PUSH: int = round(GOAL_SHAKE_PIXELS)


def _in_goal(tick: int, seat: int = 0, score: tuple[int, int] = NO_GOALS) -> HockeyState:
    """A state of tick `tick` with the puck at rest in the goal `seat` scores in."""
    return replace(HockeySimulation().initial_state(), tick=tick, puck=SCORED_INTO[seat], score=score)


def _shift(shaken: pygame.Surface, still: pygame.Surface) -> int | None:
    """How many pixels right of `still`'s the rows above the mouths sit in `shaken`, or None if no
    sideways move of up to MOST_SHIFT gives them: then the frame moved some other way."""
    width = shaken.get_width()
    for dx in range(-MOST_SHIFT, MOST_SHIFT + 1):
        moved = shaken.subsurface(pygame.Rect(max(dx, 0), 0, width - abs(dx), BAND))
        kept = still.subsurface(pygame.Rect(max(-dx, 0), 0, width - abs(dx), BAND))
        if pygame.image.tobytes(moved, "RGB") == pygame.image.tobytes(kept, "RGB"):
            return dx
    return None


def _bare_edge_is_ice(surface: pygame.Surface, dx: int) -> bool:
    """Whether the strip a shift of `dx` uncovers, top to bottom, has only the ice's colour."""
    height = surface.get_height()
    left = 0 if dx > 0 else surface.get_width() + dx
    strip = surface.subsurface(pygame.Rect(left, 0, abs(dx), height))
    return pygame.mask.from_threshold(strip, BACKGROUND, EXACT).count() == abs(dx) * height


def _text_mask(surface: pygame.Surface) -> pygame.mask.Mask:
    return pygame.mask.from_threshold(surface, GOAL_TEXT_COLOUR, EXACT)


class GoalShakeTest(unittest.TestCase):
    """The arena's shake on a goal (#142), measured against the same state drawn still: the first
    state a renderer draws is never new, so `_frame` draws it unshaken."""

    def setUp(self) -> None:
        self.renderer = HockeyRenderer()
        self.surface = pygame.Surface(WINDOW)

    def _shift_of(self, previous: HockeyState, current: HockeyState, alpha: float = 1.0) -> int | None:
        self.renderer.draw(self.surface, previous, current, alpha)
        return _shift(self.surface, _frame(current))

    def test_the_shake_pushes_all_the_way_then_swings_back_less_and_less_and_stops(self) -> None:
        self.assertEqual(goal_shake(0.0), GOAL_SHAKE_PIXELS)
        half = GOAL_SHAKE_PERIOD / 2
        swings = [goal_shake(k * half) for k in range(4)]  # the far end of each swing, one way then the other
        self.assertEqual([swing > 0.0 for swing in swings], [True, False, True, False])
        sizes = [abs(swing) for swing in swings]
        self.assertTrue(all(later < earlier for earlier, later in zip(sizes, sizes[1:])))
        left = 1.0 - half / GOAL_SHAKE_TICKS  # half a swing in: the square of the time left, not the time left
        self.assertAlmostEqual(goal_shake(half), -GOAL_SHAKE_PIXELS * left * left)
        for age in (-1.0, GOAL_SHAKE_TICKS, GOAL_SHAKE_TICKS + 1.0, math.inf):
            with self.subTest(age=age):
                self.assertEqual(goal_shake(age), 0.0)

    def test_a_goal_pushes_the_arena_towards_the_goal_it_went_in_and_the_bare_edge_is_ice(self) -> None:
        for seat, dx in ((0, PUSH), (1, -PUSH)):  # seat 0 scores in the right goal, seat 1 in the left
            with self.subTest(seat=seat):
                self.setUp()
                before, goal = _in_goal(1, seat), _in_goal(2, seat, ONE_GOAL[seat])
                self.assertEqual(self._shift_of(before, goal), dx)
                self.assertTrue(_bare_edge_is_ice(self.surface, dx))

    def test_the_goal_text_stays_still_while_the_arena_shakes(self) -> None:
        goal = _in_goal(2, 0, ONE_GOAL[0])
        self.assertEqual(self._shift_of(_in_goal(1), goal), PUSH)
        shaken, still = _text_mask(self.surface), _text_mask(_frame(goal))
        self.assertGreater(still.count(), 0)
        self.assertEqual(shaken.count(), still.count())
        self.assertEqual(shaken.overlap_area(still, (0, 0)), still.count())

    def test_the_winning_goal_does_not_shake_the_end_screen_that_draws_it_again_and_again(self) -> None:
        # Against the AI the end screen draws the playing screen's last frame with time standing still.
        won = replace(_in_goal(2, 0, (GOALS_TO_WIN, 0)), outcome=Outcome.SEAT_0_WON)
        before = _in_goal(1, 0, (GOALS_TO_WIN - 1, 0))
        for _ in range(2 * GOAL_SHAKE_TICKS):
            self.assertEqual(self._shift_of(before, won, 0.0), 0)

    def test_the_shake_follows_the_games_time_with_alpha(self) -> None:
        goal_tick = 10
        self._shift_of(_in_goal(goal_tick - 1), _in_goal(goal_tick, 0, ONE_GOAL[0]))
        shifts: list[int | None] = []
        for previous, alpha in ((goal_tick + 3, 1.0), (goal_tick + 7, 0.5), (goal_tick + GOAL_SHAKE_TICKS, 0.0)):
            shown = previous + alpha
            with self.subTest(shown_tick=shown):
                later = _in_goal(previous, 0, ONE_GOAL[0]), _in_goal(previous + 1, 0, ONE_GOAL[0])
                shifts.append(self._shift_of(*later, alpha))
                self.assertEqual(shifts[-1], round(goal_shake(shown - goal_tick)))
        self.assertEqual([shift is not None and shift < 0 for shift in shifts], [True, False, False])  # half a swing in, away
        self.assertEqual(shifts[-1], 0)

    def test_a_pause_in_the_middle_of_a_shake_holds_it_still(self) -> None:
        # A pause draws the same two states again and again, alpha still: the shake's time stands still too.
        goal_tick = 10
        self._shift_of(_in_goal(goal_tick - 1), _in_goal(goal_tick, 0, ONE_GOAL[0]))
        pause = _in_goal(goal_tick + 2, 0, ONE_GOAL[0]), _in_goal(goal_tick + 3, 0, ONE_GOAL[0])
        held = round(goal_shake(2 + HALFWAY))
        self.assertNotEqual(held, 0)
        for _ in range(2 * GOAL_SHAKE_TICKS):  # longer than a shake lasts, if each frame drawn counted
            self.assertEqual(self._shift_of(*pause, HALFWAY), held)

    def test_a_goal_on_a_tick_no_frame_ended_on_still_shakes_from_the_first_state_that_shows_it(self) -> None:
        cases = (  # the goal on tick 2: in a frame of two ticks, or in a state the guest lost by UDP
            ("two ticks in a frame", 2, _in_goal(2, 0, ONE_GOAL[0]), _in_goal(3, 0, ONE_GOAL[0])),
            ("state lost", 3, _in_goal(3, 0, ONE_GOAL[0]), _in_goal(4, 0, ONE_GOAL[0])),
        )
        for name, seen_on, previous, current in cases:
            with self.subTest(name):
                self.setUp()
                self._shift_of(_in_goal(0), _in_goal(1))
                expected = round(goal_shake(current.tick - seen_on))  # a tick after it: alpha 1 draws `current`
                self.assertNotEqual(expected, PUSH)  # so a goal seen only on `current` would fail
                self.assertEqual(self._shift_of(previous, current), expected)

    def test_a_new_match_does_not_shake(self) -> None:
        self.assertEqual(self._shift_of(_in_goal(100), _in_goal(101, 0, ONE_GOAL[0])), PUSH)
        self.assertEqual(self._shift_of(_in_goal(0), _in_goal(1), 0.0), 0)

    def test_the_first_states_drawn_do_not_shake_for_an_old_goal(self) -> None:
        self.assertEqual(self._shift_of(_in_goal(50, 0, ONE_GOAL[0]), _in_goal(51, 0, ONE_GOAL[0])), 0)


if __name__ == "__main__":
    unittest.main()
