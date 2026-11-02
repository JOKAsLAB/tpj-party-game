import unittest

import pygame

from party.minigames.hockey.debug import HITBOX_COLOUR, HULL_COLOUR, NORMAL_COLOUR, NORMAL_LENGTH
from party.minigames.hockey.obstacles import ARENA_OBSTACLES, Obstacle
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_START_INSET,
    PADDLE_THICKNESS,
    HockeySimulation,
)
from party.physics.body import Point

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
PADDLE_NORMAL_POINT: tuple[int, int] = (  # halfway along the arrow off the right edge of the left paddle
    round(PADDLE_START_INSET + PADDLE_THICKNESS / 2 + NORMAL_LENGTH / 2), round(ARENA_HEIGHT / 2),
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

    def test_the_edge_normals_of_a_paddle_show_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_NORMAL_POINT, NORMAL_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_NORMAL_POINT, NORMAL_COLOUR))


if __name__ == "__main__":
    unittest.main()
