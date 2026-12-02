import unittest
from dataclasses import replace

import pygame

from party.core.loop import TICK_RATE
from party.core.state import Outcome
from party.minigames.hockey.renderer import (
    BACKGROUND,
    GOAL_TEXT_COLOUR,
    PLAYER_COLOURS,
    PUCK_COLOUR,
    SERVE_RING_GAP,
    SERVE_RING_REACH,
    SERVE_RING_SECONDS,
    HockeyRenderer,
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


if __name__ == "__main__":
    unittest.main()
