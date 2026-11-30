import unittest

import pygame

from party.minigames.hockey.debug import BOX_COLOUR, CELL_COLOUR, HITBOX_COLOUR, HULL_COLOUR
from party.minigames.hockey.obstacles import ARENA_OBSTACLES, Obstacle
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_RADIUS,
    PADDLE_START_INSET,
    HockeySimulation,
)
from party.physics.body import Point
from party.physics.world import CELL_SIZE

NEAR: int = 1  # pixels around a point where a one pixel line may land
L_PIECE: Obstacle = next(obstacle for obstacle in ARENA_OBSTACLES if obstacle.kind.name == "l_piece")
L_OUTLINE: tuple[Point, ...] = L_PIECE.kind.outline  # from the top left corner, going round to the right
BAR_RIGHT: float = L_OUTLINE[1][0]
FOOT_TOP: float = L_OUTLINE[2][1]
FOOT_END: float = L_OUTLINE[3][0]
L_BOTTOM: float = L_OUTLINE[4][1]
L_HULL_MIDDLE: tuple[int, int] = (  # the middle of the hull's slanted edge, over the L's inner corner
    round(L_PIECE.x + (BAR_RIGHT + FOOT_END) / 2), round(L_PIECE.y + FOOT_TOP / 2),
)
L_CUT_POINT: tuple[int, int] = (round(L_PIECE.x + BAR_RIGHT), round(L_PIECE.y + (FOOT_TOP + L_BOTTOM) / 2))
PADDLE_EDGE_POINT: tuple[int, int] = (  # the rightmost point of the left paddle's circle
    round(PADDLE_START_INSET + PADDLE_RADIUS) - 1, round(ARENA_HEIGHT / 2),
)

PADDLE_BOX_CORNER: tuple[int, int] = (  # the top left corner of the left paddle's box, outside its circle
    round(PADDLE_START_INSET - PADDLE_RADIUS), round(ARENA_HEIGHT / 2 - PADDLE_RADIUS),
)
PADDLE_CELL_TOP: tuple[int, int] = (  # on the top edge of the grid cell that holds that corner
    PADDLE_BOX_CORNER[0] + 4, int(PADDLE_BOX_CORNER[1] // CELL_SIZE * CELL_SIZE),
)


def _frame(debug: bool) -> pygame.Surface:
    surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
    renderer = HockeyRenderer()
    renderer.debug = debug
    state = HockeySimulation().initial_state()
    renderer.draw(surface, state, state, 1.0)
    return surface


def _colour_near(surface: pygame.Surface, point: tuple[int, int], colour: tuple[int, int, int]) -> bool:
    x, y = point
    return any(
        tuple(surface.get_at((x + dx, y + dy)))[:3] == colour
        for dx in range(-NEAR, NEAR + 1)
        for dy in range(-NEAR, NEAR + 1)
    )


class DebugModeTest(unittest.TestCase):
    def test_the_hull_of_the_l_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), L_HULL_MIDDLE, HULL_COLOUR))
        self.assertFalse(_colour_near(_frame(False), L_HULL_MIDDLE, HULL_COLOUR))

    def test_the_cut_between_the_two_parts_of_the_l_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), L_CUT_POINT, HITBOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), L_CUT_POINT, HITBOX_COLOUR))

    def test_the_hitbox_of_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_EDGE_POINT, HITBOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_EDGE_POINT, HITBOX_COLOUR))

    def test_the_box_of_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_BOX_CORNER, BOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_BOX_CORNER, BOX_COLOUR))

    def test_the_grid_cell_round_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_CELL_TOP, CELL_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_CELL_TOP, CELL_COLOUR))


if __name__ == "__main__":
    unittest.main()
