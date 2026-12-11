import unittest

import pygame

from party.screens.menu_panel import CHOSEN_COLOUR, MARKER_GAP, PANEL_PADDING, MenuPanel
from tests.screen_doubles import SIZE, colour_mask


class MenuPanelTest(unittest.TestCase):
    def test_only_the_first_lines_can_be_chosen_when_a_count_is_given(self) -> None:
        panel = MenuPanel("T", ("a", "b", "c"), choices=2)
        panel.choose(1)
        self.assertIs(panel.marker.parent, panel.lines[1])
        with self.assertRaises(ValueError):
            panel.choose(2)

    def test_with_no_line_to_choose_none_is_chosen(self) -> None:
        panel = MenuPanel("T", ("a", "b"), choices=0)
        panel.choose(0)  # nothing to choose: does nothing
        self.assertIsNone(panel.marker.parent)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        self.assertEqual(colour_mask(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_chosen_line_alone_is_in_the_chosen_colour(self) -> None:
        panel = MenuPanel(None, ("a", "b"))
        panel.choose(1)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        top = panel.lines[1].global_position[1]
        bottom = top + panel.lines[1].size[1]
        rects = colour_mask(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertTrue(all(top <= rect.top and rect.bottom <= bottom for rect in rects))
        line = pygame.Rect(panel.lines[1].global_position, panel.lines[1].size)
        self.assertGreater(colour_mask(surface.subsurface(line), CHOSEN_COLOUR).count(), 0)  # the line, not only its marker

    def test_the_marker_sits_left_of_the_chosen_line_and_follows_the_choice(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        panel.node.offset = (100, 50)  # wherever a screen puts the panel
        for index, line in enumerate(panel.lines):
            panel.choose(index)
            x, y = line.global_position
            self.assertEqual(panel.marker.global_position, (x - MARKER_GAP - panel.marker.size[0], y))

    def test_the_backdrop_leaves_room_for_the_marker_on_both_sides_of_the_widest_line(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        margin = panel.marker.size[0] + MARKER_GAP
        self.assertEqual(panel.node.size[0], panel.lines[1].size[0] + 2 * margin + 2 * PANEL_PADDING)

    def test_moving_the_choice_moves_nothing_else(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"), choices=2)
        before = (panel.node.size, [line.offset for line in panel.lines])
        panel.choose(1)
        self.assertEqual((panel.node.size, [line.offset for line in panel.lines]), before)


if __name__ == "__main__":
    unittest.main()
