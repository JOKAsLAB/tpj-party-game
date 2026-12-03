import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

import pygame

from party.app import WINDOW_SIZE
from party.core.images import (
    AVATAR_FILES,
    IMAGES_DIR,
    MENU_BACKGROUND_FILE,
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SIZE,
    SPARK_SHEET_FILE,
    slice_sheet,
)
from party.minigames.hockey.renderer import PLAYER_COLOURS
from party.minigames.paint.renderer import PLAYER_COLOURS as PAINT_COLOURS
from party.minigames.petanque.renderer import PLAYER_COLOURS as PETANQUE_COLOURS
from tools.make_images import (
    AVATAR_MARK,
    AVATAR_MARK_SCALE,
    AVATAR_OUTLINE_WIDTH,
    AVATAR_RADIUS,
    AVATAR_SIZE,
    draw_pictures,
    make_images,
)

# Pixels right of an avatar's middle, halfway between the inner mark's edge and the outline: in
# the player's colour, in the circle and in the diamond.
IN_THE_COLOUR: int = round((AVATAR_RADIUS * AVATAR_MARK_SCALE + AVATAR_RADIUS - AVATAR_OUTLINE_WIDTH) / 2)

OPAQUE: int = 127  # a mask's alpha threshold: the pixels at least half covered
SHAPE_DIFFERENCE: float = 0.1  # of the bigger shape's pixels, at least, covered by one avatar only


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


class AvatarsTest(unittest.TestCase):
    avatars: ClassVar[tuple[pygame.Surface, ...]]

    @classmethod
    def setUpClass(cls) -> None:
        pictures = draw_pictures()
        cls.avatars = tuple(pictures[name] for name in AVATAR_FILES)

    def test_are_transparent_around_the_shape_and_opaque_in_it(self) -> None:
        middle = AVATAR_SIZE // 2 - 1  # the shape sits a pixel up and left, to make room for the shadow
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                self.assertEqual(avatar.get_size(), (AVATAR_SIZE, AVATAR_SIZE))
                self.assertEqual(avatar.get_at((0, 0)).a, 0)
                self.assertEqual(avatar.get_at((middle, middle)), (*AVATAR_MARK, 255))

    def test_wear_the_players_colours(self) -> None:
        middle = AVATAR_SIZE // 2 - 1
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                self.assertEqual(avatar.get_at((middle + IN_THE_COLOUR, middle)), (*PLAYER_COLOURS[seat], 255))

    def test_the_colours_are_the_same_in_the_three_minigames(self) -> None:
        self.assertEqual(PAINT_COLOURS, PLAYER_COLOURS)
        self.assertEqual(PETANQUE_COLOURS, PLAYER_COLOURS)

    def test_differ_in_shape_and_not_only_in_colour(self) -> None:
        # The diamond holds the whole circle, its corners are what tells them apart: count the pixels
        # only one of the two covers.
        first, second = (pygame.mask.from_surface(avatar, OPAQUE) for avatar in self.avatars)
        only_one = first.count() + second.count() - 2 * first.overlap_area(second, (0, 0))
        self.assertGreater(only_one, SHAPE_DIFFERENCE * max(first.count(), second.count()))

    def test_have_pixels_half_see_through(self) -> None:
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                alphas = {avatar.get_at((x, y)).a for x in range(AVATAR_SIZE) for y in range(AVATAR_SIZE)}
                self.assertTrue(any(0 < alpha < 255 for alpha in alphas))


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
