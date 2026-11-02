"""Draws the hockey states with pygame. It reads states and never changes them."""

import math

import pygame

from party.core.interpolation import lerp, lerp_angle
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    L_OUTLINE,
    L_X,
    L_Y,
    PADDLE_SHAPE,
    PUCK_RADIUS,
)
from party.minigames.hockey.state import HockeyState, PaddleState

Colour = tuple[int, int, int]

BACKGROUND: Colour = (20, 24, 32)
CENTRE_LINE: Colour = (90, 100, 120)
CENTRE_LINE_WIDTH: int = 2
PUCK_COLOUR: Colour = (235, 235, 235)
OBSTACLE_COLOUR: Colour = (120, 130, 150)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))


class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox."""

    __slots__ = ("_corners", "_l_outline")

    def __init__(self) -> None:
        self._corners: list[list[float]] = [[0.0, 0.0] for _ in PADDLE_SHAPE.points]  # reused
        self._l_outline: list[tuple[float, float]] = [(L_X + x, L_Y + y) for x, y in L_OUTLINE]  # never moves

    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        pygame.draw.polygon(surface, OBSTACLE_COLOUR, self._l_outline)
        puck_x = lerp(previous.puck.x, current.puck.x, alpha)
        puck_y = lerp(previous.puck.y, current.puck.y, alpha)
        pygame.draw.circle(surface, PUCK_COLOUR, (puck_x, puck_y), PUCK_RADIUS)
        for before, after, colour in zip(previous.paddles, current.paddles, PLAYER_COLOURS):
            self._draw_paddle(surface, before, after, alpha, colour)

    def _draw_paddle(
        self, surface: pygame.Surface, before: PaddleState, after: PaddleState, alpha: float,
        colour: Colour,
    ) -> None:
        x = lerp(before.x, after.x, alpha)
        y = lerp(before.y, after.y, alpha)
        angle = lerp_angle(before.angle, after.angle, alpha)
        cos, sin = math.cos(angle), math.sin(angle)
        for corner, (local_x, local_y) in zip(self._corners, PADDLE_SHAPE.points):
            corner[0] = x + local_x * cos - local_y * sin
            corner[1] = y + local_x * sin + local_y * cos
        pygame.draw.polygon(surface, colour, self._corners)
