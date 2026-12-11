import unittest

import pygame

from party.core.events import MATCH_OVER
from party.core.flow import FlowEvent
from party.core.hud import PULSE_NS, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.core.services import Sound
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.screens.match import END_INPUT_DELAY_NS, MatchOverScreen, PauseScreen, PlayingScreen
from party.screens.menu_panel import CHOSEN_COLOUR
from party.screens.screen import Screen
from tests.doubles import EventQueue, RecordingSounds, won_at_once
from tests.screen_doubles import (
    SIZE,
    SpyHud,
    SpyKeyboard,
    colour_mask,
    goal_event,
    never_down,
    posted_types,
    record_sounds,
)

MATCH_COLOUR: tuple[int, int, int] = (40, 160, 90)  # what the stand-in for the match paints


class _Painted(Screen):
    """A stand-in for the match under a menu: it paints the whole surface one colour."""

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(MATCH_COLOUR)


def _hockey(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def _loop(playing: PlayingScreen[HockeyState]) -> GameLoop[HockeyState]:
    loop = playing.match
    if loop is None:
        raise AssertionError("no match")
    return loop


class PlayingScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.keyboard: SpyKeyboard = SpyKeyboard()
        self.queue: EventQueue = EventQueue()
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            self.keyboard, _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        self.playing.new_match()
        self.playing.enter()

    def _left_x(self) -> float:
        return _loop(self.playing).current.paddles[0].x

    def test_esc_goes_back_and_never_reaches_the_keyboard(self) -> None:
        self.assertIs(self.playing.key_down(BACK_KEY), FlowEvent.BACK)
        self.playing.key_down(pygame.K_d)
        self.assertEqual(self.keyboard.pressed, [pygame.K_d])  # D got there, Esc did not

    def test_esc_sounds_as_going_back_and_the_players_keys_make_no_interface_sound(self) -> None:
        audio = record_sounds(self)
        self.playing.key_down(pygame.K_d)
        self.playing.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])
        self.playing.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_BACK])

    def test_the_other_keys_go_to_the_keyboard(self) -> None:
        start = self._left_x()
        self.assertIsNone(self.playing.key_down(pygame.K_d))
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_leaving_stops_the_clock_and_lets_go_of_the_keys(self) -> None:
        self.playing.key_down(pygame.K_d)
        self.playing.update(TICK_NS)
        moved_to = self._left_x()
        self.playing.exit()
        self.assertTrue(_loop(self.playing).paused)
        self.playing.enter()  # back from the pause, with no key down
        self.playing.update(TICK_NS)
        self.assertEqual(self._left_x(), moved_to)

    def test_a_movement_key_down_on_coming_back_moves_at_once(self) -> None:
        self.playing.exit()
        self.down.add(pygame.K_d)  # pressed while the pause was on
        start = self._left_x()
        self.playing.enter()
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_a_match_being_played_goes_on(self) -> None:
        self.assertIsNone(self.playing.update(TICK_NS))

    def _won_at_once(self) -> PlayingScreen[HockeyState]:
        return PlayingScreen(
            KeyboardController(), won_at_once, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )

    def test_a_match_that_is_won_ends(self) -> None:
        playing = self._won_at_once()
        playing.new_match()
        playing.enter()
        self.assertIsNone(playing.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        playing.update(TICK_NS)  # the minigame goes on ticking after its end
        self.assertEqual(posted_types(self.queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        playing = self._won_at_once()
        for _ in range(2):  # the match, then the rematch: each one ends
            playing.new_match()
            playing.enter()
            playing.update(TICK_NS)
            playing.exit()
        self.assertEqual(posted_types(self.queue), [MATCH_OVER, MATCH_OVER])

    def test_the_hud_hears_the_goals_only_while_the_match_is_on_screen(self) -> None:
        hud = SpyHud()
        playing = PlayingScreen(KeyboardController(), _hockey, HockeyRenderer(), hud, self.queue.events, never_down)
        playing.new_match()
        playing.enter()
        self.queue.events.publish(goal_event(0))
        self.queue.deliver()
        playing.exit()  # to the pause
        self.queue.events.publish(goal_event(1))
        self.queue.deliver()
        playing.enter()  # back: one subscription again, not two (P7 p.25)
        self.queue.events.publish(goal_event(1))
        self.queue.deliver()
        self.assertEqual([event.seat for event in hud.goals], [0, 1])

    def test_a_new_match_starts_from_the_first_tick(self) -> None:
        self.playing.update(TICK_NS)
        self.playing.exit()
        self.playing.new_match()
        self.playing.enter()
        self.assertEqual(_loop(self.playing).current.tick, 0)
        self.assertFalse(_loop(self.playing).paused)

    def test_there_is_no_playing_without_a_match(self) -> None:
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        with self.assertRaises(RuntimeError):
            playing.enter()

    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__,
            sounds,
        )
        playing.new_match()
        self.assertEqual(sounds.started, [_loop(playing).current])
        playing.enter()
        playing.update(3 * TICK_NS)  # a frame that runs three ticks
        playing.update(0)  # and one that runs none
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2, 3], []])
        playing.new_match()
        self.assertEqual(len(sounds.started), 2)


class PauseScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pause: PauseScreen = PauseScreen(_Painted())
        self.pause.enter()

    def test_continue_main_menu_and_quit_in_that_order(self) -> None:
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.RESUME)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.pause.key_down(BACK_KEY), FlowEvent.BACK)

    def test_the_stopped_match_shows_darker_under_it(self) -> None:
        surface = pygame.Surface(SIZE)
        self.pause.draw(surface)
        corner = surface.get_at((0, 0))  # far from the menu's panel
        self.assertLess(sum(corner[:3]), sum(MATCH_COLOUR))
        self.assertGreater(corner.g, 0)  # darkened, not hidden


class MatchOverScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rematches: list[bool] = []
        self.end: MatchOverScreen = MatchOverScreen(_Painted(), lambda: self.rematches.append(True))
        self.end.enter()

    def test_the_winning_goals_pulse_is_over_before_a_rematch_can_start(self) -> None:
        """The HUD stays from one match to the next, so a pulse still on would grow the last
        match's number over the new 0-0. The end ignores keys for longer than the pulse lasts."""
        self.assertGreater(END_INPUT_DELAY_NS, PULSE_NS)

    def test_the_keys_are_ignored_for_a_moment(self) -> None:
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.end.key_down(BACK_KEY))
        self.assertEqual(self.rematches, [])

    def test_a_key_ignored_makes_no_sound(self) -> None:
        audio = record_sounds(self)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])
        self.end.update(1)
        self.end.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM])

    def test_then_enter_asks_for_a_rematch(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.rematches, [True])

    def test_the_main_menu_is_the_other_option_and_esc_goes_back(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(BACK_KEY), FlowEvent.BACK)
        self.end.key_down(pygame.K_DOWN)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)

    def test_each_end_waits_again(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.end.exit()
        self.end.enter()
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))

    def test_the_options_show_only_when_they_take_keys(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.draw(surface)
        self.assertEqual(colour_mask(surface, CHOSEN_COLOUR).count(), 0)
        self.assertEqual(surface.get_at((0, 0))[:3], MATCH_COLOUR)  # the match's last frame, as it was
        self.end.update(1)
        self.end.draw(surface)
        self.assertGreater(colour_mask(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_options_go_under_the_centre_where_the_result_is(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS)
        self.end.draw(surface)
        rects = colour_mask(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertGreater(min(rect.top for rect in rects), SIZE[1] / 2)


if __name__ == "__main__":
    unittest.main()
