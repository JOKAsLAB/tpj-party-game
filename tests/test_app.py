import unittest

import pygame

from party.app import IdleController, handle_event
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState


def _loop() -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())


class HandleEventTest(unittest.TestCase):
    def test_closing_the_window_or_esc_quits(self) -> None:
        loop = _loop()
        self.assertFalse(handle_event(pygame.event.Event(pygame.QUIT), loop))
        self.assertFalse(handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), loop))

    def test_other_keys_keep_playing(self) -> None:
        self.assertTrue(handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), _loop()))

    def test_losing_focus_pauses_and_regaining_it_resumes(self) -> None:
        loop = _loop()
        self.assertTrue(handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST), loop))
        self.assertTrue(loop.paused)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        self.assertTrue(handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED), loop))
        self.assertFalse(loop.paused)

    def test_focus_gained_without_a_loss_changes_nothing(self) -> None:
        loop = _loop()
        handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED), loop)
        self.assertFalse(loop.paused)


if __name__ == "__main__":
    unittest.main()
