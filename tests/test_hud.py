import unittest
from dataclasses import replace
from typing import Any

import pygame

from party.core.events import GOAL_SCORED
from party.core.hud import (
    AVATAR_GAP, DRAW_TEXT, PULSE_NS, PULSE_PEAK, PULSE_STEPS, SCORE_ALPHA, SCORE_GAP, SCORE_TOP, TEXT_COLOUR,
    WINNER_TEXT, YOU_LOST, YOU_WON, Hud, pulse_scale, result_text, score_text,
)
from party.core.services import services
from party.core.state import Outcome, ScoreKind, State
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, GOALS_TO_WIN, HockeySimulation
from party.minigames.hockey.state import HockeyState
from tests.doubles import SHARE_START, StubImages

WIDTH: int = int(ARENA_WIDTH)
HEIGHT: int = int(ARENA_HEIGHT)
TOP_BAND: int = 80  # pixels from the top: the score fits in it
MIDDLE_BAND: int = 80  # pixels across the middle of the screen, where the result goes
LEFT_TOP: pygame.Rect = pygame.Rect(0, 0, WIDTH // 2, TOP_BAND)
RIGHT_TOP: pygame.Rect = pygame.Rect(WIDTH // 2, 0, WIDTH // 2, TOP_BAND)
MIDDLE: pygame.Rect = pygame.Rect(0, (HEIGHT - MIDDLE_BAND) // 2, WIDTH, MIDDLE_BAND)
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour
START: HockeyState = HockeySimulation().initial_state()


def _frame(state: State[Any], local_seat: int | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))  # black, so only the HUD is on it
    Hud(local_seat).draw(surface, state)
    return surface


def _pixels(surface: pygame.Surface, area: pygame.Rect) -> bytes:
    return pygame.image.tobytes(surface.subsurface(area), "RGB")


def _text_pixels(surface: pygame.Surface, area: pygame.Rect) -> int:
    return pygame.mask.from_threshold(surface.subsurface(area), TEXT_COLOUR, EXACT).count()


def _lit(surface: pygame.Surface, area: pygame.Rect) -> int:
    """How many pixels of `area` are not black: the see-through numbers blend, so none is TEXT_COLOUR."""
    return area.width * area.height - pygame.mask.from_threshold(surface.subsurface(area), (0, 0, 0), EXACT).count()


class HudTest(unittest.TestCase):
    def test_each_seats_number_sits_on_its_side_of_the_centre_line(self) -> None:
        even = _frame(START)
        left_scored = _frame(replace(START, score=(1, 0)))
        right_scored = _frame(replace(START, score=(0, 1)))
        self.assertNotEqual(_pixels(left_scored, LEFT_TOP), _pixels(even, LEFT_TOP))
        self.assertEqual(_pixels(left_scored, RIGHT_TOP), _pixels(even, RIGHT_TOP))
        self.assertNotEqual(_pixels(right_scored, RIGHT_TOP), _pixels(even, RIGHT_TOP))
        self.assertEqual(_pixels(right_scored, LEFT_TOP), _pixels(even, LEFT_TOP))

    def test_the_result_shows_only_once_a_seat_has_won(self) -> None:
        nearly = replace(START, score=(GOALS_TO_WIN - 1, 3))
        won = replace(START, score=(GOALS_TO_WIN, 3), outcome=Outcome.SEAT_0_WON)
        self.assertEqual(_text_pixels(_frame(nearly), MIDDLE), 0)
        self.assertGreater(_text_pixels(_frame(won), MIDDLE), 0)

    def test_every_end_of_a_match_has_words_that_name_the_winning_side(self) -> None:
        self.assertEqual(set(WINNER_TEXT), {outcome for outcome in Outcome if outcome is not Outcome.PLAYING})
        self.assertIn("ESQUERDA", WINNER_TEXT[Outcome.SEAT_0_WON])  # seat 0 plays on the left
        self.assertIn("DIREITA", WINNER_TEXT[Outcome.SEAT_1_WON])
        self.assertEqual(WINNER_TEXT[Outcome.DRAW], DRAW_TEXT)

    def test_a_draw_reads_the_same_on_both_pcs_and_against_the_ai(self) -> None:
        self.assertEqual({result_text(Outcome.DRAW, seat) for seat in (0, 1, None)}, {DRAW_TEXT})

    def test_a_drawn_match_shows_its_result(self) -> None:
        drawn = replace(SHARE_START, tick=1, score=(40, 40), outcome=Outcome.DRAW)
        self.assertGreater(_text_pixels(_frame(drawn), MIDDLE), 0)

    def test_a_share_shows_with_its_percent_sign(self) -> None:
        self.assertEqual(score_text(37, ScoreKind.PERCENT), "37%")
        self.assertEqual(score_text(3, ScoreKind.POINTS), "3")

    def test_in_a_room_the_word_you_sits_under_this_pcs_number_only(self) -> None:
        alone = _frame(START)  # against the AI: no word
        host, guest = _frame(START, local_seat=0), _frame(START, local_seat=1)
        self.assertNotEqual(_pixels(host, LEFT_TOP), _pixels(alone, LEFT_TOP))
        self.assertEqual(_pixels(host, RIGHT_TOP), _pixels(alone, RIGHT_TOP))
        self.assertNotEqual(_pixels(guest, RIGHT_TOP), _pixels(alone, RIGHT_TOP))
        self.assertEqual(_pixels(guest, LEFT_TOP), _pixels(alone, LEFT_TOP))

    def test_in_a_room_the_result_says_whether_this_pcs_player_won(self) -> None:
        self.assertEqual(result_text(Outcome.SEAT_0_WON, 0), YOU_WON)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, 0), YOU_LOST)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, 1), YOU_WON)
        self.assertEqual(result_text(Outcome.SEAT_0_WON, 1), YOU_LOST)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, None), WINNER_TEXT[Outcome.SEAT_1_WON])  # against the AI

    def test_in_a_room_the_drawn_result_is_whether_this_pcs_player_won(self) -> None:
        score = (GOALS_TO_WIN, GOALS_TO_WIN)  # one score line for all, so only the first line differs
        left_won = replace(START, score=score, outcome=Outcome.SEAT_0_WON)
        right_won = replace(START, score=score, outcome=Outcome.SEAT_1_WON)
        host_won = _pixels(_frame(left_won, local_seat=0), MIDDLE)
        self.assertEqual(host_won, _pixels(_frame(right_won, local_seat=1), MIDDLE))  # both winners read the same
        self.assertNotEqual(host_won, _pixels(_frame(left_won, local_seat=1), MIDDLE))
        self.assertNotEqual(host_won, _pixels(_frame(left_won), MIDDLE))  # against the AI, the side's words

    def test_a_seat_that_does_not_exist_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Hud(local_seat=2)

    def test_the_score_is_see_through_so_the_puck_shows_under_it(self) -> None:
        brightest = max(_pixels(_frame(START), LEFT_TOP))
        self.assertGreater(brightest, 0)  # the number is there
        self.assertLess(brightest, max(TEXT_COLOUR))  # but nowhere solid

    def test_text_is_rendered_again_only_when_the_score_or_the_outcome_changes(self) -> None:
        hud = Hud()
        surface = pygame.Surface((WIDTH, HEIGHT))
        hud.draw(surface, START)
        images = [number.image for number in hud.numbers]
        hud.draw(surface, replace(START, tick=1))  # a later tick with the same score
        self.assertTrue(all(number.image is image for number, image in zip(hud.numbers, images, strict=True)))
        won = replace(START, tick=2, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        hud.draw(surface, won)
        self.assertIsNot(hud.numbers[0].image, images[0])
        result = hud.result
        hud.draw(surface, replace(won, tick=3))  # the match is over, and the frames go on
        self.assertIs(hud.result, result)

    def test_a_new_kind_of_score_alone_renders_the_numbers_again(self) -> None:
        """One HUD serves every minigame against the AI. The Pinta and the hockey both start at 0-0
        and playing, so only the kind of score tells the numbers to change: from the "0" the HUD
        is made with to "0%", and back to "0"."""
        hud = Hud()
        pinta, hockey = pygame.Surface((WIDTH, HEIGHT)), pygame.Surface((WIDTH, HEIGHT))
        hud.draw(pinta, SHARE_START)
        hud.draw(hockey, START)
        whole = hockey.get_rect()
        fresh = _pixels(_frame(START), whole)
        self.assertNotEqual(_pixels(pinta, whole), fresh)
        self.assertEqual(_pixels(hockey, whole), fresh)


class HudPlacesTest(unittest.TestCase):
    """Where each part of the HUD ends up on the screen: each node is placed relative to its
    parent, and the tree adds the parents' offsets (scene graph, P9 p.16)."""

    def setUp(self) -> None:
        self.surface = pygame.Surface((WIDTH, HEIGHT))

    def test_the_numbers_sit_a_gap_away_from_each_side_of_the_centre_line_at_the_top(self) -> None:
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(10, 3)))
        left, right = hud.numbers
        self.assertEqual(left.global_position, (WIDTH // 2 - SCORE_GAP - left.size[0], SCORE_TOP))
        self.assertEqual(right.global_position, (WIDTH // 2 + SCORE_GAP, SCORE_TOP))

    def test_tu_is_centred_under_this_pcs_number_on_either_side(self) -> None:
        for seat in (0, 1):  # seat 0 plays on the left, seat 1 on the right
            hud = Hud(local_seat=seat)
            hud.draw(self.surface, START)
            you, number = hud.you, hud.numbers[seat]
            if you is None:
                self.fail("a room's HUD shows TU")
            x, y = number.global_position
            self.assertEqual(you.global_position, (x + (number.size[0] - you.size[0]) // 2, y + number.size[1]))

    def test_a_wider_number_takes_tu_along_because_tu_hangs_from_its_side(self) -> None:
        hud = Hud(local_seat=0)
        hud.draw(self.surface, START)
        you = hud.you
        if you is None:
            self.fail("a room's HUD shows TU")
        before = you.global_position[0]
        hud.draw(self.surface, replace(START, score=(10, 0)))
        number = hud.numbers[0]
        self.assertLess(you.global_position[0], before)  # the left number grew to the left, and TU with it
        self.assertEqual(you.global_position[0], number.global_position[0] + (number.size[0] - you.size[0]) // 2)

    def test_the_result_is_centred_on_the_screen(self) -> None:
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON))
        result = hud.result
        if result is None:
            self.fail("a won match shows its result")
        self.assertEqual(result.global_position, ((WIDTH - result.size[0]) // 2, (HEIGHT - result.size[1]) // 2))

    def test_there_is_no_result_while_the_match_is_on_nor_against_the_ai_any_tu(self) -> None:
        hud = Hud()
        hud.draw(self.surface, START)
        self.assertIsNone(hud.result)
        self.assertIsNone(hud.you)

    def test_a_rematch_takes_the_result_of_the_match_before_away(self) -> None:
        """The same HUD lives on into the rematch, so the result must leave its tree."""
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON))
        rematch = pygame.Surface((WIDTH, HEIGHT))
        hud.draw(rematch, START)
        self.assertIsNone(hud.result)
        whole = rematch.get_rect()
        self.assertEqual(_pixels(rematch, whole), _pixels(_frame(START), whole))  # as a new HUD draws it


class HudPulseTest(unittest.TestCase):
    """The scorer's number grows and shrinks back when the HUD hears a goal (GOAL_SCORED)."""

    def setUp(self) -> None:
        self.clock_ns: int = 0
        self.hud: Hud = Hud(now=lambda: self.clock_ns)
        self.scored: HockeyState = replace(START, tick=1, score=(1, 0))  # the left seat scored
        self.still: pygame.Surface = self._draw()  # the frame with no pulse on

    def _draw(self) -> pygame.Surface:
        surface = pygame.Surface((WIDTH, HEIGHT))  # black, so only the HUD is on it
        self.hud.draw(surface, self.scored)
        return surface

    def _goal(self, seat: int = 0) -> None:
        self.hud.goal(pygame.event.Event(GOAL_SCORED, seat=seat, score=self.scored.score, tick=self.scored.tick))

    def test_at_the_goal_the_scorers_number_is_bigger_and_the_other_one_is_not(self) -> None:
        self._goal()
        peak = self._draw()
        self.assertGreater(_lit(peak, LEFT_TOP), _lit(self.still, LEFT_TOP))
        self.assertEqual(_pixels(peak, RIGHT_TOP), _pixels(self.still, RIGHT_TOP))

    def test_mid_pulse_the_pulse_is_centred_on_the_hidden_number_and_tu_stays_on_top(self) -> None:
        self.hud = Hud(local_seat=0, now=lambda: self.clock_ns)
        self._goal()
        self.clock_ns = PULSE_NS // 2
        self._draw()
        number, glow, you = self.hud.numbers[0], self.hud.glows[0], self.hud.you
        side = number.parent
        if you is None or side is None:
            self.fail("a room's HUD shows TU, and a number hangs from its side")
        self.assertFalse(number.visible)  # the pulse shows in its place, not over it
        self.assertTrue(glow.visible)
        self.assertFalse(self.hud.glows[1].visible)
        x, y = number.global_position
        width, height = number.size
        self.assertEqual(glow.global_position, (x + (width - glow.size[0]) // 2, y + (height - glow.size[1]) // 2))
        self.assertIs(you.parent, side)
        self.assertIs(side.children[-1], you)  # drawn last, so over the pulse

    def test_a_goal_of_the_right_seat_pulses_the_right_number_and_not_the_left_one(self) -> None:
        self.scored = replace(START, tick=2, score=(1, 1))
        self.still = self._draw()
        self._goal(seat=1)
        peak = self._draw()
        self.assertGreater(_lit(peak, RIGHT_TOP), _lit(self.still, RIGHT_TOP))
        self.assertEqual(_pixels(peak, LEFT_TOP), _pixels(self.still, LEFT_TOP))

    def test_the_pulse_shows_the_scorers_new_number_and_not_the_others(self) -> None:
        """The left seat scores with the right one on 0 or on 1, then from 0 to 1: only the left
        seat's points change what pulses."""
        peaks: list[bytes] = []
        for score in ((2, 0), (2, 1), (1, 0)):
            self.hud = Hud(now=lambda: self.clock_ns)
            self.scored = replace(START, tick=3, score=score)
            self._goal()
            peaks.append(_pixels(self._draw(), LEFT_TOP))
        self.assertEqual(peaks[0], peaks[1])
        self.assertNotEqual(peaks[0], peaks[2])

    def test_the_pulse_starts_when_the_goal_is_heard_and_not_at_the_clocks_zero(self) -> None:
        self.clock_ns = 10 * PULSE_NS  # the game has been running for a while
        self._goal()
        self.assertGreater(_lit(self._draw(), LEFT_TOP), _lit(self.still, LEFT_TOP))
        self.clock_ns += PULSE_NS
        self.assertEqual(_pixels(self._draw(), LEFT_TOP), _pixels(self.still, LEFT_TOP))

    def test_the_number_shrinks_back_as_the_pulse_goes_on(self) -> None:
        self._goal()
        peak = _lit(self._draw(), LEFT_TOP)
        self.clock_ns = PULSE_NS // 2
        halfway = _lit(self._draw(), LEFT_TOP)
        self.assertLess(halfway, peak)
        self.assertGreater(halfway, _lit(self.still, LEFT_TOP))

    def test_once_the_pulse_is_over_the_frame_is_as_with_no_goal(self) -> None:
        self._goal()
        self.clock_ns = PULSE_NS
        self.assertEqual(_pixels(self._draw(), LEFT_TOP), _pixels(self.still, LEFT_TOP))

    def test_a_shares_pulse_keeps_its_percent_sign(self) -> None:
        """37 pulses once as goals and once as a share, the Pinta's score: the share's pulse keeps
        its percent sign, so it is the wider of the two, and at its peak it is wider than the "37%"
        it stands in for, as every pulse is wider than its number."""
        surface = pygame.Surface((WIDTH, HEIGHT))
        widths: list[tuple[int, int]] = []  # each HUD's pulse at its peak and the number it stands in for
        for scored in (replace(START, tick=1, score=(37, 0)), replace(SHARE_START, tick=1, score=(37, 0))):
            hud = Hud(now=lambda: self.clock_ns)
            hud.draw(surface, scored)  # the frame of the goal comes before its event, as in the game
            hud.goal(pygame.event.Event(GOAL_SCORED, seat=0, score=scored.score, tick=scored.tick))
            hud.draw(surface, scored)
            widths.append((hud.glows[0].size[0], hud.numbers[0].size[0]))
        (goals_pulse, _), (share_pulse, share_number) = widths
        self.assertGreater(share_pulse, goals_pulse)
        self.assertGreater(share_pulse, share_number)

    def test_the_sizes_are_rendered_at_the_goal_and_not_on_each_frame(self) -> None:
        self._goal()
        sizes = self.hud._pulse
        self.assertEqual(len(sizes), PULSE_STEPS)
        self.clock_ns = PULSE_NS // 3
        self._draw()
        self.assertIs(self.hud._pulse, sizes)

    def test_the_pulse_starts_at_its_peak_and_eases_back_to_the_numbers_size(self) -> None:
        self.assertEqual(pulse_scale(0.0), PULSE_PEAK)
        self.assertEqual(pulse_scale(1.0), 1.0)
        steps = [pulse_scale(step / PULSE_STEPS) for step in range(PULSE_STEPS + 1)]
        self.assertEqual(steps, sorted(steps, reverse=True))
        first_drop, last_drop = steps[0] - steps[1], steps[-2] - steps[-1]
        self.assertGreater(first_drop, last_drop)  # slower as it gets there: no jump at the end


class HudAvatarTest(unittest.TestCase):
    """Each player's avatar beside its number (ADR 0060), with the stub's pictures: seat 0's green,
    seat 1's blue."""

    def setUp(self) -> None:
        self.images = StubImages((WIDTH, HEIGHT))
        services.provide_images(self.images)
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        self.surface = pygame.Surface((WIDTH, HEIGHT))

    def test_each_seats_avatar_sits_a_gap_outside_its_number_centred_on_its_height(self) -> None:
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(10, 3)))
        (left_avatar, right_avatar), (left, right) = hud.avatars, hud.numbers
        x, y = left.global_position
        left_place = (x - AVATAR_GAP - left_avatar.size[0], y + (left.size[1] - left_avatar.size[1]) // 2)
        self.assertEqual(left_avatar.global_position, left_place)
        x, y = right.global_position
        right_place = (x + right.size[0] + AVATAR_GAP, y + (right.size[1] - right_avatar.size[1]) // 2)
        self.assertEqual(right_avatar.global_position, right_place)
        for avatar, channel in ((left_avatar, 1), (right_avatar, 2)):  # green on the left, blue on the right
            x, y = avatar.global_position
            middle = self.surface.get_at((x + avatar.size[0] // 2, y + avatar.size[1] // 2))
            self.assertGreater(middle[channel], 0)

    def test_a_wider_number_on_the_right_takes_its_avatar_along(self) -> None:
        hud = Hud()
        hud.draw(self.surface, START)
        before = hud.avatars[1].global_position[0]
        narrow = hud.numbers[1].size[0]
        hud.draw(self.surface, replace(START, score=(0, 10)))
        self.assertEqual(hud.avatars[1].global_position[0] - before, hud.numbers[1].size[0] - narrow)

    def test_the_avatars_are_see_through_as_the_numbers_and_the_services_pictures_stay_as_they_were(self) -> None:
        hud = Hud()
        for avatar in hud.avatars:
            self.assertEqual(avatar.image.get_alpha(), SCORE_ALPHA)
        for picture in self.images.avatars:
            self.assertIn(picture.get_alpha(), (None, 255))

    def test_with_no_pictures_the_hud_has_no_avatars(self) -> None:
        services.provide_images(None)
        self.assertEqual(Hud().avatars, ())


if __name__ == "__main__":
    unittest.main()
