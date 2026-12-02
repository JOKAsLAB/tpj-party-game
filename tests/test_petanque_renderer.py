import math
import unittest
from dataclasses import replace

import pygame

from party.minigames.petanque.renderer import (
    AIM_LENGTH,
    BALL_LIFT,
    CIRCLE_COLOUR,
    DOT_COLOUR,
    FIELD_COLOUR,
    JACK_COLOUR,
    MARKED_SEAT,
    PLAYER_COLOURS,
    POINT_RING_COLOUR,
    SHADOW_COLOUR,
    SPARE_GAP,
    SPARE_STEP,
    STONE_COLOUR,
    TARGET_RADIUS,
    PetanqueRenderer,
)
from party.minigames.petanque.simulation import (
    BALL_RADIUS,
    CIRCLE_RADIUS,
    CIRCLE_X,
    CIRCLE_Y,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    STRAIGHT,
    PetanqueSimulation,
    landing_point,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, BallState, JackState, PetanqueState, Phase
from party.minigames.petanque.stones import STONES

WIDTH: int = int(FIELD_WIDTH)
HEIGHT: int = int(FIELD_HEIGHT)
JACK: tuple[float, float] = (400.0, 260.0)
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks
START_STATE: PetanqueState = PetanqueSimulation(jack_spots=(JACK,)).initial_state()
EMPTY_SPOT: tuple[int, int] = (100, 100)  # away from the circle, the jack and the score
NO_BALLS_LEFT: tuple[int, int] = (0, 0)


def _frame(renderer: PetanqueRenderer, state: PetanqueState, previous: PetanqueState | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer.draw(surface, state if previous is None else previous, state, HALFWAY)
    return surface


def _colour(frame: pygame.Surface, x: float, y: float) -> tuple[int, int, int]:
    return tuple(frame.get_at((round(x), round(y)))[:3])  # type: ignore[return-value]


def _spare(seat: int, index: int) -> tuple[float, float]:
    """Where the `index`-th ball seat `seat` has still to throw is drawn."""
    side = -1 if seat == 0 else 1
    return CIRCLE_X + side * (CIRCLE_RADIUS + SPARE_GAP + BALL_RADIUS + index * SPARE_STEP), CIRCLE_Y


def _centre(seat: int) -> tuple[int, int, int]:
    """The colour at the centre of a ball of `seat`: the dot on MARKED_SEAT's."""
    return DOT_COLOUR if seat == MARKED_SEAT else PLAYER_COLOURS[seat]


def _rolling(balls: tuple[BallState, ...], jack: JackState = JackState(*JACK)) -> PetanqueState:
    return replace(START_STATE, phase=Phase.MOVING, balls=balls, jack=jack, balls_left=NO_BALLS_LEFT)


def _round_over(balls: tuple[BallState, ...], jack: JackState = JackState(*JACK)) -> PetanqueState:
    return replace(_rolling(balls, jack), phase=Phase.ROUND_OVER)


class PetanqueRendererTest(unittest.TestCase):
    def test_the_field_the_circle_and_the_jack(self) -> None:
        frame = _frame(PetanqueRenderer(), START_STATE)
        self.assertEqual(_colour(frame, *EMPTY_SPOT), FIELD_COLOUR)
        self.assertEqual(_colour(frame, CIRCLE_X + CIRCLE_RADIUS - 1, CIRCLE_Y), CIRCLE_COLOUR)
        self.assertEqual(_colour(frame, *JACK), JACK_COLOUR)

    def test_the_stones_are_drawn_where_the_physics_has_them(self) -> None:
        frame = _frame(PetanqueRenderer(), START_STATE)
        bare = _frame(PetanqueRenderer(stones=()), START_STATE)
        for stone in STONES:
            with self.subTest(stone=stone):
                self.assertEqual(_colour(frame, stone.x, stone.y), STONE_COLOUR)
                self.assertEqual(_colour(bare, stone.x, stone.y), FIELD_COLOUR)

    def test_a_jack_off_the_field_is_not_drawn(self) -> None:
        frame = _frame(PetanqueRenderer(), _round_over((), JackState(*JACK, in_play=False)))
        self.assertEqual(_colour(frame, *JACK), FIELD_COLOUR)

    def test_a_ball_in_the_air_casts_its_shadow_below_it(self) -> None:
        x, y, z = 300.0, 300.0, 60.0
        frame = _frame(PetanqueRenderer(), _rolling((BallState(0, x, y, z),)))
        self.assertEqual(_colour(frame, x, y), SHADOW_COLOUR)
        self.assertEqual(_colour(frame, x, y - z * BALL_LIFT), PLAYER_COLOURS[0])

    def test_only_the_marked_seats_balls_carry_a_dot(self) -> None:
        balls = (BallState(0, 300.0, 300.0), BallState(1, 500.0, 300.0))
        frame = _frame(PetanqueRenderer(), _rolling(balls))
        for ball in balls:
            with self.subTest(seat=ball.seat):
                dotted = ball.seat == MARKED_SEAT
                self.assertEqual(_colour(frame, ball.x, ball.y), DOT_COLOUR if dotted else PLAYER_COLOURS[ball.seat])
                self.assertEqual(_colour(frame, ball.x + BALL_RADIUS - 2, ball.y), PLAYER_COLOURS[ball.seat])

    def test_each_seats_balls_still_to_throw_wait_on_its_side_of_the_circle(self) -> None:
        frame = _frame(PetanqueRenderer(), replace(START_STATE, phase=Phase.MOVING, balls_left=(BALLS_PER_SEAT, 1)))
        for index in range(BALLS_PER_SEAT):
            self.assertEqual(_colour(frame, *_spare(0, index)), PLAYER_COLOURS[0], f"left, ball {index}")
        self.assertEqual(_colour(frame, *_spare(1, 0)), DOT_COLOUR)
        self.assertEqual(_colour(frame, *_spare(1, 1)), FIELD_COLOUR)

    def test_the_thrower_holds_its_next_ball_in_the_circle_and_not_in_its_row(self) -> None:
        last = BALLS_PER_SEAT - 1
        for seat in range(len(PLAYER_COLOURS)):
            with self.subTest(seat=seat):
                aiming = replace(START_STATE, thrower=seat, balls_left=(BALLS_PER_SEAT, BALLS_PER_SEAT))
                frame = _frame(PetanqueRenderer(), aiming)
                self.assertEqual(_colour(frame, CIRCLE_X, CIRCLE_Y), _centre(seat))
                self.assertEqual(_colour(frame, CIRCLE_X + BALL_RADIUS - 2, CIRCLE_Y), PLAYER_COLOURS[seat])
                self.assertEqual(_colour(frame, *_spare(seat, last)), FIELD_COLOUR)  # it left the row
                self.assertEqual(_colour(frame, *_spare(1 - seat, last)), _centre(1 - seat))
        moving = replace(START_STATE, phase=Phase.MOVING)
        self.assertEqual(_colour(_frame(PetanqueRenderer(), moving), CIRCLE_X, CIRCLE_Y), FIELD_COLOUR)  # thrown

    def test_the_aim_shows_in_the_throwers_colour(self) -> None:
        on_the_line = (CIRCLE_X, CIRCLE_Y - (CIRCLE_RADIUS + AIM_LENGTH) / 2)  # straight ahead, past the ring
        for seat in range(len(PLAYER_COLOURS)):
            with self.subTest(seat=seat):
                frame = _frame(PetanqueRenderer(), replace(START_STATE, thrower=seat, aim=STRAIGHT))
                self.assertEqual(_colour(frame, *on_the_line), PLAYER_COLOURS[seat])

    def test_a_ring_marks_where_a_charged_throw_would_land(self) -> None:
        charging = replace(START_STATE, charge=0.5)
        x, y = landing_point(charging.aim, charging.charge)
        on_the_ring = (x + TARGET_RADIUS - 1, y)
        self.assertEqual(_colour(_frame(PetanqueRenderer(), START_STATE), *on_the_ring), FIELD_COLOUR)
        self.assertEqual(_colour(_frame(PetanqueRenderer(), charging), *on_the_ring), PLAYER_COLOURS[0])

    def test_rolling_balls_and_jack_are_drawn_between_the_last_two_ticks(self) -> None:
        jack_x, jack_y = JACK
        before = _rolling((BallState(0, 300.0, 400.0),), JackState(jack_x, jack_y))
        after = _rolling((BallState(0, 340.0, 400.0),), JackState(jack_x + 40.0, jack_y))
        frame = _frame(PetanqueRenderer(), after, before)
        self.assertEqual(_colour(frame, 320.0 - BALL_RADIUS + 2, 400.0), PLAYER_COLOURS[0])  # inside it halfway, not at 340
        self.assertEqual(_colour(frame, jack_x + 20.0, jack_y), JACK_COLOUR)
        self.assertEqual(_colour(frame, jack_x + 40.0 + 4, jack_y), FIELD_COLOUR)  # not where the current tick has it

    def test_a_ball_just_thrown_is_drawn_where_the_current_tick_has_it(self) -> None:
        aiming = replace(START_STATE, balls_left=NO_BALLS_LEFT)
        thrown = _rolling((BallState(0, CIRCLE_X, CIRCLE_Y - 40.0, 60.0),))  # high enough to leave its shadow
        frame = _frame(PetanqueRenderer(), thrown, aiming)
        self.assertEqual(_colour(frame, CIRCLE_X, CIRCLE_Y - 40.0), SHADOW_COLOUR)

    def test_a_new_round_draws_the_jack_at_its_new_spot_at_once(self) -> None:
        jack_x, jack_y = JACK
        ended = _round_over((), JackState(jack_x + 80.0, jack_y))  # where the last round left it
        frame = _frame(PetanqueRenderer(), START_STATE, ended)
        self.assertEqual(_colour(frame, *JACK), JACK_COLOUR)
        self.assertEqual(_colour(frame, jack_x + 40.0, jack_y), FIELD_COLOUR)  # not on its way between the two

    def test_after_a_round_a_ring_round_the_jack_passes_through_the_losers_best_ball(self) -> None:
        jack_x, jack_y = JACK
        losers_best = 80.0
        balls = (
            BallState(0, jack_x + 30.0, jack_y), BallState(1, jack_x - losers_best, jack_y),
            BallState(1, jack_x - 150.0, jack_y),
        )
        frame = _frame(PetanqueRenderer(), _round_over(balls))
        self.assertEqual(_colour(frame, jack_x, jack_y + losers_best - 1), POINT_RING_COLOUR)
        self.assertEqual(_colour(frame, jack_x, jack_y + 150.0 - 1), FIELD_COLOUR)

    def test_no_ring_after_a_void_round_or_with_no_ball_of_the_loser(self) -> None:
        jack_x, jack_y = JACK
        cases = {
            "jack out": _round_over((BallState(0, jack_x + 30.0, jack_y),), JackState(*JACK, in_play=False)),
            "tie": _round_over((BallState(0, jack_x + 50.0, jack_y), BallState(1, jack_x - 50.0, jack_y))),
            "loser without balls": _round_over((BallState(0, jack_x + 50.0, jack_y),)),
        }
        for name, state in cases.items():
            with self.subTest(name):
                frame = _frame(PetanqueRenderer(), state)
                ring = {_colour(frame, jack_x + 50.0 * math.cos(a), jack_y + 49.0 * math.sin(a)) for a in (1.0, 2.0, 4.0)}
                self.assertNotIn(POINT_RING_COLOUR, ring)

    def test_the_debug_view_draws_more(self) -> None:
        renderer = PetanqueRenderer()
        plain = pygame.image.tobytes(_frame(renderer, START_STATE), "RGB")
        renderer.debug = True
        self.assertNotEqual(pygame.image.tobytes(_frame(renderer, START_STATE), "RGB"), plain)


if __name__ == "__main__":
    unittest.main()
