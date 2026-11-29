import unittest

import pygame

from party.ui.node import ImageNode
from party.ui.panel import centred, column

BACKDROP: tuple[int, int, int] = (10, 12, 16)
GAP: int = 3
PADDING: int = 5


def _line(width: int, height: int) -> ImageNode:
    return ImageNode(pygame.Surface((width, height)))


class CentredTest(unittest.TestCase):
    def test_the_space_left_is_split_in_two(self) -> None:
        self.assertEqual(centred(100, 40), 30)

    def test_an_odd_space_rounds_down_as_pygame_does(self) -> None:
        self.assertEqual(centred(100, 41), 29)  # 29.5: pygame would draw it at 29 too

    def test_a_thing_wider_than_its_space_starts_before_it(self) -> None:
        self.assertEqual(centred(10, 15), -3)  # -2.5 rounds down: 3 pixels stick out on the left and 2 on the right


class ColumnTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lines = [_line(20, 10), _line(50, 12), _line(30, 8)]
        self.box = column(self.lines, GAP, PADDING, BACKDROP)

    def test_the_backdrop_fits_the_widest_line_and_every_line_with_their_gaps(self) -> None:
        self.assertEqual(self.box.size, (50 + 2 * PADDING, 10 + 12 + 8 + 2 * GAP + 2 * PADDING))
        self.assertEqual(self.box.colour, BACKDROP)

    def test_a_minimum_width_wider_than_every_line_sets_the_width(self) -> None:
        box = column([_line(20, 10)], GAP, PADDING, BACKDROP, min_width=70)
        self.assertEqual(box.size[0], 70 + 2 * PADDING)

    def test_each_line_is_centred_across_the_backdrop(self) -> None:
        width = self.box.size[0]
        self.assertEqual([line.offset[0] for line in self.lines], [(width - 20) // 2, PADDING, (width - 30) // 2])

    def test_the_lines_go_down_one_under_the_other_a_gap_apart(self) -> None:
        tops = [line.offset[1] for line in self.lines]
        self.assertEqual(tops, [PADDING, PADDING + 10 + GAP, PADDING + 10 + GAP + 12 + GAP])

    def test_the_lines_are_the_backdrops_children_so_they_move_with_it(self) -> None:
        self.assertEqual(self.box.children, tuple(self.lines))
        self.box.offset = (100, 200)
        self.assertEqual(self.lines[1].global_position, (100 + PADDING, 200 + PADDING + 10 + GAP))

    def test_a_column_needs_a_line(self) -> None:
        with self.assertRaises(ValueError):
            column([], GAP, PADDING, BACKDROP)


if __name__ == "__main__":
    unittest.main()
