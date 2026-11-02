import unittest

import pygame

from party.app import handle_event, hockey_against_ai
from party.core.keyboard import DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_NS, GameLoop
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState

FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer


def _game() -> tuple[GameLoop[HockeyState], KeyboardController, HockeyRenderer]:
    keyboard = KeyboardController()
    return hockey_against_ai(keyboard), keyboard, HockeyRenderer()


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _left_x(loop: GameLoop[HockeyState]) -> float:
    return loop.current.paddles[0].x


class HandleEventTest(unittest.TestCase):
    def test_closing_the_window_or_esc_quits(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertFalse(handle_event(pygame.event.Event(pygame.QUIT), loop, keyboard, renderer))
        self.assertFalse(handle_event(_key(pygame.KEYDOWN, pygame.K_ESCAPE), loop, keyboard, renderer))

    def test_other_keys_keep_playing(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertTrue(handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), loop, keyboard, renderer))
        self.assertTrue(handle_event(_key(pygame.KEYUP, pygame.K_SPACE), loop, keyboard, renderer))

    def test_f3_switches_the_debug_drawing_and_keeps_playing(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertFalse(renderer.debug)
        self.assertTrue(handle_event(_key(pygame.KEYDOWN, DEBUG_KEY), loop, keyboard, renderer))
        self.assertTrue(renderer.debug)
        handle_event(_key(pygame.KEYUP, DEBUG_KEY), loop, keyboard, renderer)
        handle_event(_key(pygame.KEYDOWN, DEBUG_KEY), loop, keyboard, renderer)
        self.assertFalse(renderer.debug)

    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop, keyboard, renderer = _game()
        start = _left_x(loop)
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertGreater(_left_x(loop), start)

    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop, keyboard, renderer = _game()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        moved_to = _left_x(loop)
        handle_event(_key(pygame.KEYUP, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertEqual(_left_x(loop), moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop, keyboard, renderer = _game()
        left_start, right_start = _left_x(loop), loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        for _ in range(WATCHED_TICKS):
            loop.advance(TICK_NS)
        self.assertGreater(_left_x(loop), left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck

    def test_losing_focus_pauses_and_regaining_it_resumes(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertTrue(handle_event(FOCUS_LOST, loop, keyboard, renderer))
        self.assertTrue(loop.paused)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        self.assertTrue(handle_event(FOCUS_GAINED, loop, keyboard, renderer))
        self.assertFalse(loop.paused)

    def test_focus_gained_without_a_loss_changes_nothing(self) -> None:
        loop, keyboard, renderer = _game()
        handle_event(FOCUS_GAINED, loop, keyboard, renderer)
        self.assertFalse(loop.paused)

    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """The key goes up in another window, so its release never arrives; the Neutral stops it."""
        loop, keyboard, renderer = _game()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        moved_to = _left_x(loop)
        handle_event(FOCUS_LOST, loop, keyboard, renderer)
        handle_event(FOCUS_GAINED, loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertEqual(_left_x(loop), moved_to)


if __name__ == "__main__":
    unittest.main()
