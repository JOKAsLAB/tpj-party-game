import math
import unittest
from dataclasses import replace

import pygame

from party.minigames.petanque.mcts import MctsTargets
from party.minigames.petanque.renderer import (
    AIM_LENGTH,
    BALL_LIFT,
    CIRCLE_COLOUR,
    DOT_COLOUR,
    DOT_RADIUS,
    FIELD_COLOUR,
    FULL_DOT_COLOUR,
    FULL_DOT_EDGE_COLOUR,
    FULL_DOT_RADIUS,
    JACK_COLOUR,
    MARKED_SEAT,
    NO_POINTS_BACKDROP_COLOUR,
    NO_POINTS_COLOUR,
    NO_POINTS_PADDING,
    NO_POINTS_SIZE,
    NO_POINTS_Y,
    PLAYER_COLOURS,
    POINT_RING_COLOUR,
    SEARCH_CHOSEN_RADIUS,
    SEARCH_CHOSEN_WIDTH,
    SEARCH_COLOUR,
    SEARCH_EDGE,
    SEARCH_EDGE_COLOUR,
    SEARCH_MAX_RADIUS,
    SEARCH_MIN_RADIUS,
    SHADOW_COLOUR,
    SPARE_GAP,
    SPARE_STEP,
    SQUASH,
    SQUASH_TICKS,
    STONE_COLOUR,
    TARGET_RADIUS,
    PetanqueRenderer,
    squashing,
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
from party.minigames.petanque.state import BALLS_PER_SEAT, CHARGE_MAX, BallState, JackState, PetanqueState, Phase
from party.minigames.petanque.stones import STONES
from tests.wcag import GRAPHICS_CONTRAST, contrast

WIDTH: int = int(FIELD_WIDTH)
HEIGHT: int = int(FIELD_HEIGHT)
JACK: tuple[float, float] = (400.0, 260.0)
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks
START_STATE: PetanqueState = PetanqueSimulation(jack_spots=(JACK,)).initial_state()
EMPTY_SPOT: tuple[int, int] = (100, 100)  # away from the circle, the jack and the score
NO_BALLS_LEFT: tuple[int, int] = (0, 0)
CENTRING_SLACK: float = 2.0  # pixels: the first and last letters' sides are not quite the same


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

    def test_a_round_with_no_points_says_so_under_the_score(self) -> None:
        jack_x, jack_y = JACK
        cases = {
            "jack out": (_round_over((BallState(0, jack_x + 30.0, jack_y),), JackState(*JACK, in_play=False)), True),
            "tie": (_round_over((BallState(0, jack_x + 50.0, jack_y), BallState(1, jack_x - 50.0, jack_y))), True),
            "points": (_round_over((BallState(0, jack_x + 50.0, jack_y),)), False),
        }
        top = round(NO_POINTS_Y) - NO_POINTS_SIZE // 2
        for name, (state, says) in cases.items():
            with self.subTest(name):
                band = _frame(PetanqueRenderer(), state).subsurface(pygame.Rect(0, top, WIDTH, NO_POINTS_SIZE))
                colours = {band.get_at((x, y))[:3] for x in range(band.get_width()) for y in range(band.get_height())}
                self.assertEqual(NO_POINTS_COLOUR in colours, says)

    def test_the_no_points_words_are_centred_on_a_dark_backdrop_that_hides_what_lies_under_them(self) -> None:
        # a tie round the jack, right under the words: neither ball nor the jack shows through them
        middle = FIELD_WIDTH / 2
        side = 3 * BALL_RADIUS
        balls = (BallState(0, middle - side, NO_POINTS_Y), BallState(1, middle + side, NO_POINTS_Y))
        frame = _frame(PetanqueRenderer(), _round_over(balls, JackState(middle, NO_POINTS_Y)))
        top = round(NO_POINTS_Y) - NO_POINTS_SIZE // 2
        band = frame.subsurface(pygame.Rect(0, top, WIDTH, NO_POINTS_SIZE))
        lit = [x for x in range(WIDTH) for y in range(NO_POINTS_SIZE) if band.get_at((x, y))[:3] == NO_POINTS_COLOUR]
        self.assertAlmostEqual((min(lit) + max(lit)) / 2, middle, delta=CENTRING_SLACK)
        dark = [
            x for x in range(WIDTH) for y in range(NO_POINTS_SIZE)
            if band.get_at((x, y))[:3] == NO_POINTS_BACKDROP_COLOUR
        ]
        self.assertGreaterEqual(min(lit) - min(dark), NO_POINTS_PADDING)  # a margin of backdrop each side of the words
        self.assertGreaterEqual(max(dark) - max(lit), NO_POINTS_PADDING)
        reach = side + BALL_RADIUS
        under = band.subsurface(pygame.Rect(round(middle - reach), 0, round(2 * reach), NO_POINTS_SIZE))
        colours = {under.get_at((x, y))[:3] for x in range(under.get_width()) for y in range(under.get_height())}
        self.assertTrue(colours.isdisjoint({*PLAYER_COLOURS, DOT_COLOUR, JACK_COLOUR}))
        self.assertLessEqual({NO_POINTS_COLOUR, NO_POINTS_BACKDROP_COLOUR}, colours)
        self.assertGreaterEqual(contrast(NO_POINTS_COLOUR, NO_POINTS_BACKDROP_COLOUR), GRAPHICS_CONTRAST)

    def test_a_full_charge_puts_a_light_dot_rimmed_in_dark_in_the_target_ring(self) -> None:
        for charge, middle in (
            (CHARGE_MAX / 2, FIELD_COLOUR), (CHARGE_MAX * 0.99, FIELD_COLOUR), (CHARGE_MAX, FULL_DOT_COLOUR)
        ):
            with self.subTest(charge=charge):
                state = replace(START_STATE, charge=charge)  # aims straight ahead, over bare earth
                x, y = landing_point(state.aim, charge)
                frame = _frame(PetanqueRenderer(), state)
                self.assertEqual(_colour(frame, x, y), middle)
        self.assertEqual(_colour(frame, x + FULL_DOT_RADIUS, y), FULL_DOT_EDGE_COLOUR)

    def test_the_full_charge_dot_stands_out_on_whatever_it_lies_on(self) -> None:
        state = replace(START_STATE, charge=CHARGE_MAX)
        x, y = landing_point(state.aim, CHARGE_MAX)
        frame = _frame(PetanqueRenderer(), state)
        light, dark = _colour(frame, x, y), _colour(frame, x + FULL_DOT_RADIUS, y)
        grounds = {
            "earth": FIELD_COLOUR, "stone": STONE_COLOUR, "left ball": PLAYER_COLOURS[0],
            "right ball": PLAYER_COLOURS[1], "jack": JACK_COLOUR,
        }
        for name, ground in grounds.items():
            with self.subTest(name):  # one of its two tones, at least, stands out
                self.assertGreaterEqual(max(contrast(light, ground), contrast(dark, ground)), GRAPHICS_CONTRAST)

    def test_the_debug_view_draws_more(self) -> None:
        renderer = PetanqueRenderer()
        plain = pygame.image.tobytes(_frame(renderer, START_STATE), "RGB")
        renderer.debug = True
        self.assertNotEqual(pygame.image.tobytes(_frame(renderer, START_STATE), "RGB"), plain)

    def test_in_debug_the_last_search_shows_its_points_larger_the_more_tried_and_a_ring_round_the_one_played(self) -> None:
        search = MctsTargets()
        search.points.extend([(300.0, 200.0), (500.0, 200.0)])
        search.visits.extend([1, 8])
        search.chosen = 1
        renderer = PetanqueRenderer(targets=search)
        plain = _frame(renderer, START_STATE)
        renderer.debug = True
        frame = _frame(renderer, START_STATE)
        self.assertNotEqual(_colour(plain, 300, 200), SEARCH_COLOUR)
        self.assertEqual(_colour(frame, 300, 200), SEARCH_COLOUR)
        self.assertEqual(_colour(frame, 500 + SEARCH_MAX_RADIUS - 1, 200), SEARCH_COLOUR)  # the most tried: the largest
        self.assertNotEqual(_colour(frame, 300 + SEARCH_MIN_RADIUS + 2, 200), SEARCH_COLOUR)  # tried once: near the smallest
        self.assertEqual(_colour(frame, 500 + SEARCH_CHOSEN_RADIUS - 1, 200), SEARCH_COLOUR)  # the ring
        self.assertNotEqual(_colour(frame, 300 + SEARCH_CHOSEN_RADIUS - 1, 200), SEARCH_COLOUR)

    def test_each_dot_grows_from_the_smallest_by_its_share_of_the_most_visits(self) -> None:
        search = MctsTargets()
        search.points.extend([(300.0, 200.0), (450.0, 200.0), (600.0, 200.0)])
        search.visits.extend([4, 8, 8])
        renderer = PetanqueRenderer(targets=search)
        renderer.debug = True
        frame = _frame(renderer, START_STATE)
        half = int(SEARCH_MIN_RADIUS + (SEARCH_MAX_RADIUS - SEARCH_MIN_RADIUS) * 4 / 8)  # pygame drops the fraction
        self.assertEqual(_colour(frame, 300 + half - 1, 200), SEARCH_COLOUR)
        self.assertEqual(_colour(frame, 300 + half, 200), SEARCH_EDGE_COLOUR)
        self.assertNotIn(_colour(frame, 300 + half + SEARCH_EDGE, 200), (SEARCH_COLOUR, SEARCH_EDGE_COLOUR))
        for x in (450, 600):  # the two most tried, the same size
            with self.subTest(x=x):
                self.assertEqual(_colour(frame, x + SEARCH_MAX_RADIUS - 1, 200), SEARCH_COLOUR)
                self.assertEqual(_colour(frame, x + SEARCH_MAX_RADIUS, 200), SEARCH_EDGE_COLOUR)

    def test_the_search_points_and_ring_stand_out_on_whatever_they_lie_on(self) -> None:
        search = MctsTargets()
        search.points.append((300.0, 200.0))
        search.visits.append(1)
        search.chosen = 0
        renderer = PetanqueRenderer(targets=search)
        renderer.debug = True
        frame = _frame(renderer, START_STATE)
        dot = (_colour(frame, 300, 200), _colour(frame, 300 + int(SEARCH_MAX_RADIUS), 200))
        ring = (
            _colour(frame, 300 + SEARCH_CHOSEN_RADIUS - 1, 200),
            _colour(frame, 300 + SEARCH_CHOSEN_RADIUS, 200),  # its rim outside
            _colour(frame, 300 + SEARCH_CHOSEN_RADIUS - SEARCH_CHOSEN_WIDTH - SEARCH_EDGE, 200),  # and inside
        )
        self.assertEqual(dot, (SEARCH_COLOUR, SEARCH_EDGE_COLOUR))
        self.assertEqual(ring, (SEARCH_COLOUR, SEARCH_EDGE_COLOUR, SEARCH_EDGE_COLOUR))
        grounds = {
            "earth": FIELD_COLOUR, "stone": STONE_COLOUR, "left ball": PLAYER_COLOURS[0],
            "right ball": PLAYER_COLOURS[1], "jack": JACK_COLOUR,
        }
        for name, ground in grounds.items():
            with self.subTest(name):  # one of the two tones, at least, stands out
                self.assertGreaterEqual(
                    max(contrast(SEARCH_COLOUR, ground), contrast(SEARCH_EDGE_COLOUR, ground)), GRAPHICS_CONTRAST
                )

    def test_with_no_search_yet_the_debug_view_draws_no_point(self) -> None:
        renderer = PetanqueRenderer(targets=MctsTargets())
        renderer.debug = True
        plain = PetanqueRenderer()
        plain.debug = True
        self.assertEqual(
            pygame.image.tobytes(_frame(renderer, START_STATE), "RGB"), pygame.image.tobytes(_frame(plain, START_STATE), "RGB")
        )


WIDE: tuple[float, float] = (EMPTY_SPOT[0] + BALL_RADIUS + 1, EMPTY_SPOT[1] + 2)  # beside a round ball, in a squashed one
TOP: tuple[float, float] = (EMPTY_SPOT[0], EMPTY_SPOT[1] - BALL_RADIUS + 2)  # in a round ball, over a squashed one
SQUASHED_MIDDLE: tuple[float, float] = (EMPTY_SPOT[0], EMPTY_SPOT[1] + 2)  # a squashed ball's middle, lower than a round one's


def _ball(z: float, tick: int, seat: int = 0) -> PetanqueState:
    """One ball at EMPTY_SPOT, `z` high, at `tick`."""
    return replace(_rolling((BallState(seat, *EMPTY_SPOT, z),)), tick=tick)


def _landed(renderer: PetanqueRenderer, seat: int = 0) -> int:
    """Draw `seat`'s ball coming down and landing, and return the tick it lands on."""
    _frame(renderer, _ball(4.0, 2, seat), _ball(10.0, 1, seat))
    _frame(renderer, _ball(0.0, 3, seat), _ball(4.0, 2, seat))
    return 3


class LandingSquashTest(unittest.TestCase):
    def test_a_ball_squashes_most_as_it_lands_then_rounds_fast_at_first_and_slower_after(self) -> None:
        self.assertEqual(squashing(-0.5), 0.0)  # still coming down
        self.assertEqual(squashing(0.0), SQUASH)
        ticks = [squashing(age) for age in range(SQUASH_TICKS + 1)]
        drops = [now - after for now, after in zip(ticks, ticks[1:])]
        self.assertTrue(all(drop > 0.0 for drop in drops))
        self.assertTrue(all(now > after for now, after in zip(drops, drops[1:])))  # each tick it rounds less than the last
        self.assertEqual(squashing(SQUASH_TICKS), 0.0)

    def test_a_ball_that_lands_is_drawn_wider_and_lower_then_round_again(self) -> None:
        renderer = PetanqueRenderer()
        landed = _landed(renderer)
        colour = PLAYER_COLOURS[0]
        coming_down = _frame(renderer, _ball(0.0, landed, 0), _ball(4.0, landed - 1))  # drawn halfway: in the air
        self.assertNotEqual(_colour(coming_down, *WIDE), colour)
        squashed = _frame(renderer, _ball(0.0, landed + 1), _ball(0.0, landed))
        self.assertEqual(_colour(squashed, *WIDE), colour)
        self.assertEqual(_colour(squashed, *TOP), FIELD_COLOUR)  # no shadow peeps out over it
        later = landed + SQUASH_TICKS
        round_again = _frame(renderer, _ball(0.0, later + 1), _ball(0.0, later))
        self.assertEqual(_colour(round_again, *TOP), colour)
        self.assertNotEqual(_colour(round_again, *WIDE), colour)

    def test_the_dot_of_the_marked_seat_squashes_with_its_ball(self) -> None:
        for seat in range(len(PLAYER_COLOURS)):
            with self.subTest(seat=seat):
                renderer = PetanqueRenderer()
                landed = _landed(renderer, seat)
                squashed = _frame(renderer, _ball(0.0, landed + 1, seat), _ball(0.0, landed, seat))
                self.assertEqual(_colour(squashed, *SQUASHED_MIDDLE), _centre(seat))
                round_dot_top = (EMPTY_SPOT[0], EMPTY_SPOT[1] - DOT_RADIUS + 1)  # in a round ball's dot, not a squashed one's
                self.assertEqual(_colour(squashed, *round_dot_top), PLAYER_COLOURS[seat])

    def test_a_ball_first_drawn_on_the_ground_does_not_squash(self) -> None:
        frame = _frame(PetanqueRenderer(), _ball(0.0, 5), _ball(0.0, 4))
        self.assertEqual(_colour(frame, *TOP), PLAYER_COLOURS[0])

    def test_a_ball_squashes_about_as_many_pixels_as_it_covers_round(self) -> None:
        renderer = PetanqueRenderer()
        landed = _landed(renderer)
        squashed = _frame(renderer, _ball(0.0, landed + 1), _ball(0.0, landed))
        round_ball = _frame(PetanqueRenderer(), _ball(0.0, landed + 1), _ball(0.0, landed))
        box = pygame.Rect(0, 0, 4 * BALL_RADIUS, 4 * BALL_RADIUS)
        box.center = EMPTY_SPOT
        counts = [
            sum(_colour(frame, x, y) == PLAYER_COLOURS[0] for x in range(box.left, box.right) for y in range(box.top, box.bottom))
            for frame in (squashed, round_ball)
        ]
        self.assertAlmostEqual(counts[0] / counts[1], 1.0, delta=0.1)  # whole pixels: the area is kept within a tenth

    def test_a_landing_whose_state_never_reached_the_renderer_still_squashes(self) -> None:
        renderer = PetanqueRenderer()
        _frame(renderer, _ball(4.0, 2), _ball(10.0, 1))
        # ticks 3 and 4, the landing's with its LAND bit, never come: three ticks in one frame, or lost by UDP
        coming_down = _frame(renderer, _ball(0.0, 6), _ball(0.0, 5))
        self.assertNotEqual(_colour(coming_down, *WIDE), PLAYER_COLOURS[0])  # seen at tick 6, drawn at 5.5: not yet
        frame = _frame(renderer, _ball(0.0, 7), _ball(0.0, 6))
        self.assertEqual(_colour(frame, *WIDE), PLAYER_COLOURS[0])

    def test_a_slot_whose_ball_went_forgets_its_landing(self) -> None:
        renderer = PetanqueRenderer()
        landed = _landed(renderer)
        gone = replace(_ball(0.0, landed + 1), balls=())  # undone, or a new round
        _frame(renderer, gone, _ball(0.0, landed))
        frame = _frame(renderer, _ball(0.0, landed + 2), gone)  # another ball in its slot, on the ground
        self.assertEqual(_colour(frame, *TOP), PLAYER_COLOURS[0])


if __name__ == "__main__":
    unittest.main()
