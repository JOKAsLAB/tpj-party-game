import unittest

import pygame

from party.ui.node import BoxNode, ImageNode, Node

RED: tuple[int, int, int] = (255, 0, 0)
BLUE: tuple[int, int, int] = (0, 0, 255)
BLACK: tuple[int, int, int] = (0, 0, 0)
CANVAS: tuple[int, int] = (40, 30)


def _dot(colour: tuple[int, int, int]) -> pygame.Surface:
    dot = pygame.Surface((1, 1))
    dot.fill(colour)
    return dot


def _lit(surface: pygame.Surface) -> list[tuple[int, int]]:
    """The pixels that are not black, left to right and top to bottom."""
    width, height = surface.get_size()
    return [(x, y) for y in range(height) for x in range(width) if surface.get_at((x, y))[:3] != BLACK]


class GlobalPositionTest(unittest.TestCase):
    def test_a_root_is_where_its_offset_says(self) -> None:
        self.assertEqual(Node((3, 4)).global_position, (3, 4))

    def test_a_node_is_its_offset_away_from_its_parent_all_the_way_up(self) -> None:
        root = Node((10, 20))
        middle = root.add(Node((5, -2)))
        leaf = middle.add(Node((1, 1)))
        self.assertEqual(leaf.global_position, (16, 19))

    def test_moving_a_parent_moves_everything_under_it_and_leaves_the_offsets_alone(self) -> None:
        root = Node()
        leaf = root.add(Node()).add(Node((7, 8)))
        root.offset = (100, 50)
        self.assertEqual(leaf.global_position, (107, 58))
        self.assertEqual(leaf.offset, (7, 8))


class TreeTest(unittest.TestCase):
    def test_add_returns_the_child_and_keeps_the_order(self) -> None:
        root = Node()
        first, second = Node(), Node()
        self.assertIs(root.add(first), first)
        root.add(second)
        self.assertEqual(root.children, (first, second))
        self.assertIs(second.parent, root)

    def test_a_child_added_to_another_parent_leaves_the_first(self) -> None:
        old, new, child = Node(), Node((50, 0)), Node((1, 0))
        old.add(child)
        new.add(child)
        self.assertEqual(old.children, ())
        self.assertIs(child.parent, new)
        self.assertEqual(child.global_position, (51, 0))

    def test_a_node_cannot_go_under_itself_or_under_a_node_below_it(self) -> None:
        root = Node()
        below = root.add(Node()).add(Node())
        with self.assertRaises(ValueError):
            root.add(root)
        with self.assertRaises(ValueError):
            below.add(root)
        self.assertIsNone(root.parent)  # the refused move changed nothing

    def test_a_removed_child_leaves_the_tree_and_is_no_longer_drawn(self) -> None:
        root = Node()
        child = root.add(ImageNode(_dot(RED), (1, 1)))
        root.remove(child)
        self.assertEqual(root.children, ())
        self.assertIsNone(child.parent)
        surface = pygame.Surface(CANVAS)
        root.draw(surface)
        self.assertEqual(_lit(surface), [])

    def test_only_a_child_can_be_removed(self) -> None:
        root, stranger = Node(), Node()
        with self.assertRaises(ValueError):
            root.remove(stranger)


class DrawTest(unittest.TestCase):
    def setUp(self) -> None:
        self.surface = pygame.Surface(CANVAS)  # black

    def test_an_image_draws_at_its_place_on_the_screen(self) -> None:
        root = Node((10, 5))
        root.add(Node((3, 2))).add(ImageNode(_dot(RED), (1, 1)))
        root.draw(self.surface)
        self.assertEqual(_lit(self.surface), [(14, 8)])

    def test_a_box_fills_its_rectangle_at_its_place(self) -> None:
        root = Node((2, 3))
        root.add(BoxNode((4, 2), BLUE, (1, 0)))
        root.draw(self.surface)
        self.assertEqual(_lit(self.surface), [(x, y) for y in (3, 4) for x in range(3, 7)])

    def test_a_child_draws_over_its_parent_and_a_later_child_over_an_earlier_one(self) -> None:
        box = BoxNode((3, 1), BLUE)
        box.add(ImageNode(_dot(RED), (1, 0)))
        box.add(ImageNode(_dot(BLUE), (1, 0)))
        box.draw(self.surface)
        self.assertEqual(self.surface.get_at((1, 0))[:3], BLUE)  # the second dot, over the first
        box.children[1].visible = False
        box.draw(self.surface)
        self.assertEqual(self.surface.get_at((1, 0))[:3], RED)

    def test_a_hidden_node_hides_everything_under_it(self) -> None:
        root = Node()
        group = root.add(Node())
        group.add(ImageNode(_dot(RED), (5, 5)))
        group.visible = False
        root.draw(self.surface)
        self.assertEqual(_lit(self.surface), [])

    def test_a_new_image_shows_on_the_next_draw_at_the_same_place(self) -> None:
        node = ImageNode(_dot(RED), (2, 2))
        node.image = _dot(BLUE)
        node.draw(self.surface)
        self.assertEqual(self.surface.get_at((2, 2))[:3], BLUE)
        self.assertEqual(node.size, (1, 1))


if __name__ == "__main__":
    unittest.main()
