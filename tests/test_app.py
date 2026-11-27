import unittest
from collections.abc import Callable

import pygame

from party.app import build_flow, handle_event, hockey_against_ai, switch_debug, update_screen
from party.core.flow import Flow, ScreenId, next_screen
from party.core.hud import Hud
from party.core.keyboard import BACK_KEY, DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_NS, GameLoop
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState
from party.screens import END_INPUT_DELAY_NS, MenuScreen, PlayingScreen, Screen
from tests.doubles import won_at_once

FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WINDOW_CLOSED: pygame.event.Event = pygame.event.Event(pygame.QUIT)
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _tap(flow: Flow[Screen], key: int) -> None:
    handle_event(_key(pygame.KEYDOWN, key), flow)
    handle_event(_key(pygame.KEYUP, key), flow)


class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self._assemble(hockey_against_ai)

    def _assemble(self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]]) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes."""
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            KeyboardController(), make_match, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(self.playing)

    def _match(self) -> GameLoop[HockeyState]:
        loop = self.playing.match
        if loop is None:
            raise AssertionError("no match")
        return loop

    def _start_match(self) -> GameLoop[HockeyState]:
        for _ in range(3):  # Jogar, Hóquei, Contra a IA
            _tap(self.flow, pygame.K_RETURN)
        return self._match()

    def _tick(self, ticks: int = 1) -> None:
        """Frames of one tick each, through the window loop's own step."""
        for _ in range(ticks):
            update_screen(self.flow, TICK_NS)

    def test_the_game_opens_on_the_main_menu_with_no_match(self) -> None:
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
        self.assertIsNone(self.playing.match)

    def test_three_enters_start_the_hockey_against_the_ai(self) -> None:
        loop = self._start_match()
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertEqual(loop.current.tick, 0)

    def test_closing_the_window_quits_from_the_menu(self) -> None:
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_closing_the_window_quits_from_a_match(self) -> None:
        self._start_match()
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop = self._start_match()
        start = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        self.assertGreater(loop.current.paddles[0].x, start)

    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYUP, pygame.K_d), self.flow)
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop = self._start_match()
        left_start, right_start = loop.current.paddles[0].x, loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick(WATCHED_TICKS)
        self.assertGreater(loop.current.paddles[0].x, left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck

    def test_esc_pauses_a_match_and_esc_again_resumes_it(self) -> None:
        loop = self._start_match()
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)  # the clock stopped
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertFalse(loop.paused)

    def test_losing_focus_in_a_match_opens_the_pause_and_coming_back_keeps_it(self) -> None:
        loop = self._start_match()
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        handle_event(FOCUS_GAINED, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)  # the player chooses when to go on
        self.assertTrue(loop.paused)

    def test_losing_focus_on_a_menu_changes_nothing(self) -> None:
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """The key goes up in another window, so its release never arrives; the Neutral stops it."""
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(FOCUS_LOST, self.flow)
        handle_event(FOCUS_GAINED, self.flow)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_pause_leads_back_to_the_main_menu(self) -> None:
        self._start_match()
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)  # Menu principal
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_match_played_to_the_end_offers_a_rematch_that_starts_another(self) -> None:
        self._assemble(won_at_once)  # the left seat wins on the first tick
        old = self._start_match()
        self._tick()
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)
        update_screen(self.flow, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by
        _tap(self.flow, pygame.K_RETURN)  # Revanche
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsNot(self._match(), old)
        self.assertEqual(self._match().current.tick, 0)

    def test_no_option_of_any_menu_is_a_dead_end(self) -> None:
        """An option with no rule would run its action and leave the player where they were."""
        for screen_id, screen in self.flow.screens.items():
            if isinstance(screen, MenuScreen):
                for item in screen.items:
                    self.assertIsNot(next_screen(screen_id, item.event), screen_id, (screen_id, item.label))


class SwitchDebugTest(unittest.TestCase):
    def test_f3_switches_the_debug_drawing_as_it_goes_down(self) -> None:
        renderer = HockeyRenderer()
        self.assertFalse(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer))
        self.assertTrue(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYUP, DEBUG_KEY), renderer))  # taken, so it never reaches the flow
        self.assertTrue(renderer.debug)  # but going up switches nothing
        switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer)
        self.assertFalse(renderer.debug)

    def test_every_other_event_goes_on_to_the_flow(self) -> None:
        renderer = HockeyRenderer()
        events = {
            "enter": _key(pygame.KEYDOWN, pygame.K_RETURN),
            "esc going up": _key(pygame.KEYUP, BACK_KEY),
            "window closed": WINDOW_CLOSED,
            "focus lost": FOCUS_LOST,
        }
        for name, event in events.items():
            with self.subTest(name):
                self.assertFalse(switch_debug(event, renderer))
        self.assertFalse(renderer.debug)


if __name__ == "__main__":
    unittest.main()
