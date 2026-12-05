import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

import pygame

from party.app import WINDOW_SIZE
from party.core.images import (
    IMAGES_DIR,
    MENU_BACKGROUND_FILE,
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SIZE,
    SPARK_SHEET_FILE,
    slice_sheet,
)
from tools.make_images import draw_pictures, make_images

OPAQUE: int = 127  # a mask's alpha threshold: the pixels at least half covered


class MakeImagesTest(unittest.TestCase):
    pictures: ClassVar[dict[str, pygame.Surface]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.pictures = draw_pictures()  # drawn once: the background takes a while

    def test_the_saved_files_are_what_the_script_draws(self) -> None:
        for name, drawn in self.pictures.items():
            with self.subTest(name):
                saved = pygame.image.load(IMAGES_DIR / name)
                self.assertEqual(saved.get_size(), drawn.get_size())
                same = pygame.image.tobytes(saved, "RGBA") == pygame.image.tobytes(drawn, "RGBA")
                self.assertTrue(same, f"{name} is not what the script draws: python -m tools.make_images")

    def test_saves_every_picture_where_it_is_told(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            paths = make_images(Path(folder) / "images")
            self.assertEqual(sorted(path.name for path in paths), sorted(self.pictures))
            self.assertTrue(all(path.is_file() for path in paths))

    def test_the_background_fills_the_window(self) -> None:
        self.assertEqual(self.pictures[MENU_BACKGROUND_FILE].get_size(), WINDOW_SIZE)


class SparkSheetTest(unittest.TestCase):
    frames: ClassVar[tuple[pygame.Surface, ...]]

    @classmethod
    def setUpClass(cls) -> None:
        sheet = draw_pictures()[SPARK_SHEET_FILE]
        cls.frames = slice_sheet(sheet, SPARK_FRAME_SIZE)

    def test_has_one_square_frame_per_step(self) -> None:
        self.assertEqual([frame.get_size() for frame in self.frames], [(SPARK_FRAME_SIZE,) * 2] * SPARK_FRAME_COUNT)

    def test_starts_with_a_white_flash(self) -> None:
        middle = SPARK_FRAME_SIZE // 2
        self.assertEqual(self.frames[0].get_at((middle, middle)), (255, 255, 255, 255))

    def test_fades_after_the_flash(self) -> None:
        covered = [pygame.mask.from_surface(frame, OPAQUE).count() for frame in self.frames[1:]]
        self.assertGreater(covered[0], covered[-1])

    def test_no_frame_reaches_its_edge(self) -> None:
        # A frame that touched its edge would bleed into the next one when the sheet is scaled.
        last = SPARK_FRAME_SIZE - 1
        edge = [(i, 0) for i in range(SPARK_FRAME_SIZE)] + [(i, last) for i in range(SPARK_FRAME_SIZE)]
        edge += [(0, i) for i in range(SPARK_FRAME_SIZE)] + [(last, i) for i in range(SPARK_FRAME_SIZE)]
        for index, frame in enumerate(self.frames):
            with self.subTest(frame=index):
                self.assertEqual(max(frame.get_at(point).a for point in edge), 0)


if __name__ == "__main__":
    unittest.main()
