import os
import unittest
from unittest import mock

import pygame

from party.app import WINDOW_SIZE
from party.core.images import (
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SECONDS,
    SPARK_FRAME_SIZE,
    SPARK_SCALES,
    frame_at,
    load_images,
    slice_sheet,
)
from party.core.services import Spark

FRAME: float = SPARK_FRAME_SECONDS


class SliceSheetTest(unittest.TestCase):
    def test_cuts_the_frames_left_to_right(self) -> None:
        sheet = pygame.Surface((30, 8))
        for index, shade in enumerate((10, 20, 30)):
            sheet.fill((shade, 0, 0), (index * 10, 0, 10, 8))
        frames = slice_sheet(sheet, 10)
        self.assertEqual([frame.get_size() for frame in frames], [(10, 8)] * 3)
        self.assertEqual([frame.get_at((5, 4))[0] for frame in frames], [10, 20, 30])

    def test_copies_no_pixels(self) -> None:
        sheet = pygame.Surface((20, 4))
        first, _ = slice_sheet(sheet, 10)
        self.assertIs(first.get_parent(), sheet)
        sheet.fill((200, 0, 0))  # painting the sheet paints the frame: they share the pixels
        self.assertEqual(first.get_at((0, 0))[0], 200)


class FrameAtTest(unittest.TestCase):
    def test_starts_on_the_first_frame(self) -> None:
        self.assertEqual(frame_at(0.0, FRAME, SPARK_FRAME_COUNT), 0)

    def test_each_frame_shows_its_time(self) -> None:
        for index in range(SPARK_FRAME_COUNT):
            with self.subTest(index=index):
                self.assertEqual(frame_at((index + 0.5) * FRAME, FRAME, SPARK_FRAME_COUNT), index)

    def test_is_over_after_the_last_frame(self) -> None:
        self.assertIsNone(frame_at((SPARK_FRAME_COUNT + 0.5) * FRAME, FRAME, SPARK_FRAME_COUNT))

    def test_has_not_started_before_its_start(self) -> None:
        self.assertIsNone(frame_at(-0.5 * FRAME, FRAME, SPARK_FRAME_COUNT))

    def test_lasts_the_same_on_any_screen(self) -> None:
        # The frames drawn at 60 Hz and at 240 Hz in the spark's time: the faster screen draws more
        # of them, and both show the same frames, each as long.
        for hertz in (60, 240):
            with self.subTest(hertz=hertz):
                times = [draw / hertz for draw in range(hertz)]
                shown = [frame_at(t, FRAME, SPARK_FRAME_COUNT) for t in times]
                last = max(t for t, frame in zip(times, shown) if frame is not None)
                self.assertEqual({frame for frame in shown if frame is not None}, set(range(SPARK_FRAME_COUNT)))
                self.assertLess(last, SPARK_FRAME_COUNT * FRAME)


class LoadImagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)

    def test_needs_the_window_first(self) -> None:
        # convert and convert_alpha turn a picture into the window's pixel format: no window, no format.
        with self.assertRaises(pygame.error):
            load_images()

    def test_the_background_is_opaque_and_fills_the_window(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        background = load_images().menu_background()
        assert background is not None
        self.assertEqual(background.get_size(), WINDOW_SIZE)
        self.assertFalse(background.get_flags() & pygame.SRCALPHA)  # convert: no alpha to blend

    def test_the_avatars_keep_their_alpha(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for seat in (0, 1):
            with self.subTest(seat=seat):
                avatar = images.avatar(seat)
                assert avatar is not None
                self.assertTrue(avatar.get_flags() & pygame.SRCALPHA)  # convert_alpha: alpha per pixel
                self.assertEqual(avatar.get_at((0, 0)).a, 0)

    def test_each_spark_has_every_frame_at_its_size(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for spark, scale in SPARK_SCALES.items():
            with self.subTest(spark.name):
                frames = images.spark_frames(spark)
                side = round(SPARK_FRAME_SIZE * scale)
                self.assertEqual([frame.get_size() for frame in frames], [(side, side)] * SPARK_FRAME_COUNT)

    def test_the_spark_frames_keep_their_alpha(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for spark in SPARK_SCALES:
            with self.subTest(spark.name):
                for frame in images.spark_frames(spark):
                    self.assertTrue(frame.get_flags() & pygame.SRCALPHA)  # convert_alpha: the ice shows around it
                    self.assertEqual(frame.get_at((0, 0)).a, 0)

    def test_the_wall_frames_at_the_sheets_size_share_one_sheet(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        frames = load_images().spark_frames(Spark.WALL)
        self.assertEqual(len({id(frame.get_parent()) for frame in frames}), 1)


if __name__ == "__main__":
    unittest.main()
