import contextlib
import io
import os
import unittest
from collections import defaultdict
from unittest import mock

import pygame

from tools.measure_focus_keys import (
    EARLY, LOOKBACK_MS, NO_KEY, NO_LOSS, ON_TIME, FocusLoss, Kind, KeyUp, Seen, early_key_ups, focus_losses, summary,
    watch,
)

FRAME_MS: float = 4.0  # a frame at 240 FPS: the times of the log only matter for the lookback
SPACE: int = pygame.K_SPACE
D: int = pygame.K_d
FAST_CAP: int = 1_000  # frames per second for the window test: it only needs one frame
WINDOW: tuple[int, int] = (1, 1)  # the dummy driver's window: flip needs one, of any size


def _at(frame: int, kind: Kind, key: int = NO_KEY) -> Seen:
    return Seen(frame, frame * FRAME_MS, kind, key)


class FocusLossesTest(unittest.TestCase):
    def test_a_key_up_before_the_loss_in_its_frame_is_on_time(self) -> None:
        log = [_at(1, Kind.DOWN, SPACE), _at(9, Kind.UP, SPACE), _at(9, Kind.FOCUS_LOST)]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, 0, True),))])
        self.assertEqual(early_key_ups(losses), [])

    def test_a_key_up_a_frame_before_the_loss_is_early(self) -> None:
        log = [_at(1, Kind.DOWN, SPACE), _at(8, Kind.UP, SPACE), _at(9, Kind.FOCUS_LOST)]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, -1, True),))])
        self.assertEqual(early_key_ups(losses), [KeyUp(SPACE, -1, True)])

    def test_a_key_held_at_the_loss_gets_its_key_up_after_it_or_never(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(2, Kind.DOWN, D), _at(9, Kind.FOCUS_LOST), _at(9, Kind.UP, D),
            _at(40, Kind.FOCUS_GAINED),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, None, False), KeyUp(D, 0, False)))])
        self.assertEqual(early_key_ups(losses), [])

    def test_a_key_let_go_longer_ago_than_the_lookback_is_left_out(self) -> None:
        loss_frame = 2 + int(LOOKBACK_MS / FRAME_MS) + 1
        log = [_at(1, Kind.DOWN, D), _at(2, Kind.UP, D), _at(loss_frame, Kind.FOCUS_LOST)]
        self.assertEqual(focus_losses(log), [FocusLoss(loss_frame, ())])

    def test_each_loss_reports_its_own_keys(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(5, Kind.UP, SPACE), _at(5, Kind.FOCUS_LOST), _at(60, Kind.FOCUS_GAINED),
            _at(70, Kind.DOWN, D), _at(80, Kind.FOCUS_LOST), _at(90, Kind.UP, D),
        ]
        self.assertEqual(
            focus_losses(log),
            [FocusLoss(5, (KeyUp(SPACE, 0, True),)), FocusLoss(80, (KeyUp(D, 10, False),))],
        )

    def test_a_key_up_counts_for_its_own_loss_only_even_with_the_next_one_close(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(5, Kind.UP, SPACE), _at(5, Kind.FOCUS_LOST), _at(7, Kind.FOCUS_GAINED),
            _at(10, Kind.FOCUS_LOST),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(5, (KeyUp(SPACE, 0, True),)), FocusLoss(10, ())])
        self.assertEqual(early_key_ups(losses), [])

    def test_a_key_up_that_came_after_a_loss_is_not_reported_again_at_the_next(self) -> None:
        log = [
            _at(1, Kind.DOWN, D), _at(5, Kind.FOCUS_LOST), _at(5, Kind.UP, D), _at(7, Kind.FOCUS_GAINED),
            _at(10, Kind.FOCUS_LOST),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(5, (KeyUp(D, 0, False),)), FocusLoss(10, ())])
        self.assertEqual(early_key_ups(losses), [])

    def test_a_key_let_go_and_pressed_again_counts_as_held_and_not_as_early(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(3, Kind.UP, SPACE), _at(5, Kind.DOWN, SPACE), _at(9, Kind.FOCUS_LOST),
            _at(9, Kind.UP, SPACE),
        ]
        self.assertEqual(focus_losses(log), [FocusLoss(9, (KeyUp(SPACE, 0, False),))])

    def test_a_key_let_go_twice_before_the_loss_reports_its_last_key_up(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(3, Kind.UP, SPACE), _at(5, Kind.DOWN, SPACE), _at(9, Kind.UP, SPACE),
            _at(9, Kind.FOCUS_LOST),
        ]
        self.assertEqual(focus_losses(log), [FocusLoss(9, (KeyUp(SPACE, 0, True),))])

    def test_a_key_up_exactly_the_lookback_before_the_loss_is_reported(self) -> None:
        log = [Seen(1, 0.0, Kind.DOWN, D), Seen(2, 0.0, Kind.UP, D), Seen(30, LOOKBACK_MS, Kind.FOCUS_LOST)]
        self.assertEqual(focus_losses(log), [FocusLoss(30, (KeyUp(D, -28, True),))])


class SummaryTest(unittest.TestCase):
    def test_with_no_loss_it_says_so(self) -> None:
        self.assertEqual(summary([]), NO_LOSS)

    def test_a_loss_with_no_key_says_so_and_is_on_time(self) -> None:
        self.assertEqual(summary([FocusLoss(5, ())]).splitlines(), ["Focus lost in frame 5:", "  no key held", ON_TIME])

    def test_each_key_up_reads_as_where_it_came_and_one_frame_early_turns_the_verdict(self) -> None:
        losses = [
            FocusLoss(9, (KeyUp(SPACE, 0, True), KeyUp(D, 3, False))),
            FocusLoss(40, (KeyUp(SPACE, -1, True), KeyUp(D, None, False))),
        ]
        self.assertEqual(summary(losses).splitlines(), [
            "Focus lost in frame 9:",
            "  space: KEYUP before the loss, in the same frame",
            "  d: KEYUP after the loss, 3 frame(s) later",
            "Focus lost in frame 40:",
            "  space: KEYUP before the loss, 1 frame(s) earlier",
            "  d: no KEYUP until the end",
            EARLY,
        ])


class WatchTest(unittest.TestCase):
    """The probe's window loop on pygame's own queue, with no window (SDL's dummy driver)."""

    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode(WINDOW)
        pygame.event.clear()

    def test_the_window_logs_the_keys_and_the_focus_in_one_frame_and_esc_ends(self) -> None:
        pressed = defaultdict(bool, {D: True, pygame.K_RETURN: True, pygame.K_LALT: True})  # down at the focus gain
        self.enterContext(mock.patch("pygame.key.get_pressed", return_value=pressed))
        for event in (
            pygame.event.Event(pygame.KEYUP, key=SPACE), pygame.event.Event(pygame.WINDOWFOCUSLOST),
            pygame.event.Event(pygame.MOUSEMOTION), pygame.event.Event(pygame.WINDOWFOCUSGAINED),
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        ):
            pygame.event.post(event)
        console = io.StringIO()
        with contextlib.redirect_stdout(console):
            log = watch(FAST_CAP)
        self.assertEqual(
            [(seen.frame, seen.kind, seen.key, seen.down) for seen in log],
            [(1, Kind.UP, SPACE, ()), (1, Kind.FOCUS_LOST, NO_KEY, ()), (1, Kind.FOCUS_GAINED, NO_KEY, (D,))],
        )  # the mouse is not logged, the Enter and the Alt are not a player's keys, and the Esc ends
        lines = console.getvalue().splitlines()
        self.assertEqual(len(lines), len(log))  # each event printed as it was logged
        self.assertTrue(lines[0].endswith("KEYUP             space"))
        self.assertTrue(lines[2].endswith("game keys down: d"))

    def test_closing_the_window_ends_too(self) -> None:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.assertEqual(watch(FAST_CAP), [])


if __name__ == "__main__":
    unittest.main()
