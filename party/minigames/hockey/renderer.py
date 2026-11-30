"""Draws the hockey states with pygame. It reads states and never changes them."""

import pygame

from party.core.interpolation import lerp
from party.core.state import Outcome
from party.minigames.hockey.data import Colour
from party.minigames.hockey.debug import HockeyDebugView
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.powerups import POWERUPS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    GOAL_TOP,
    GOAL_WIDTH,
    PADDLE_SHAPE,
    POWERUP_RADIUS,
    PUCK_RADIUS,
    goal_holding_puck,
)
from party.minigames.hockey.state import NO_POWERUP, HockeyEvent, HockeyState, PaddleState
from party.physics.outline import Corner, place


BACKGROUND: Colour = (20, 24, 32)
CENTRE_LINE: Colour = (90, 100, 120)
CENTRE_LINE_WIDTH: int = 2
PUCK_COLOUR: Colour = (235, 235, 235)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
GOAL_MARK_WIDTH: int = 6  # pixels of each goal's mouth painted along its edge, in its defender's colour
GOAL_TEXT: str = "GOLO"
GOAL_TEXT_SIZE: int = 120  # pixels: the default font's height, big enough to read from the sofa
GOAL_TEXT_COLOUR: Colour = (245, 245, 245)


class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox.
    The window is the arena, so a puck in a goal is off the screen: each goal's mouth is painted
    on its edge, and while the puck is in a goal and the match goes on, which is the pause after
    a goal, GOAL_TEXT says what happened. A serve puts the bodies back in one jump, so on its tick
    they are drawn where they are: sliding there would show a puck where it never was. With
    `debug` on, the debug view draws the physics on top."""

    __slots__ = ("debug", "_obstacles", "_debug_view", "_goal_marks", "_goal_text", "_goal_text_at")

    def __init__(self) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._obstacles: list[tuple[Colour, list[Corner]]] = []  # they never move: placed once
        for obstacle in ARENA_OBSTACLES:
            outline = [[0.0, 0.0] for _ in obstacle.kind.outline]
            place(obstacle.kind.outline, obstacle.x, obstacle.y, obstacle.angle, outline)
            self._obstacles.append((obstacle.kind.colour, outline))
        self._debug_view: HockeyDebugView = HockeyDebugView()
        self._goal_marks: tuple[tuple[Colour, pygame.Rect], ...] = tuple(  # the mouths never move either
            (colour, pygame.Rect(int(x), int(GOAL_TOP), GOAL_MARK_WIDTH, int(GOAL_WIDTH)))
            for colour, x in zip(PLAYER_COLOURS, (0, ARENA_WIDTH - GOAL_MARK_WIDTH))
        )
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        text = pygame.font.Font(None, GOAL_TEXT_SIZE).render(GOAL_TEXT, True, GOAL_TEXT_COLOUR)
        self._goal_text: pygame.Surface = text  # rendered once: pygame makes a new surface per render
        self._goal_text_at: tuple[float, float] = (
            (ARENA_WIDTH - text.get_width()) / 2, (ARENA_HEIGHT - text.get_height()) / 2,
        )

    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        if HockeyEvent.SERVE in current.events:
            previous = current  # a jump, not a motion: nothing to draw between the two
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        for colour, mouth in self._goal_marks:
            pygame.draw.rect(surface, colour, mouth)
        for colour, outline in self._obstacles:
            pygame.draw.polygon(surface, colour, outline)
        if self.debug:
            self._debug_view.draw_broad_phase(surface, current)
            self._debug_view.draw_static(surface)
        powerup = current.powerup
        if powerup.kind != NO_POWERUP:
            centre = (powerup.x, powerup.y)
            pygame.draw.circle(surface, POWERUPS.kinds[powerup.kind - 1].colour, centre, POWERUP_RADIUS)
            if self.debug:
                self._debug_view.draw_powerup(surface, centre)
        puck_x = lerp(previous.puck.x, current.puck.x, alpha)
        puck_y = lerp(previous.puck.y, current.puck.y, alpha)
        pygame.draw.circle(surface, PUCK_COLOUR, (puck_x, puck_y), PUCK_RADIUS)
        if self.debug:
            self._debug_view.draw_puck(surface, puck_x, puck_y, current.puck.vx, current.puck.vy)
        for before, after, colour in zip(previous.paddles, current.paddles, PLAYER_COLOURS):
            self._draw_paddle(surface, before, after, alpha, colour)
        if current.outcome is Outcome.PLAYING and goal_holding_puck(current.puck.x) is not None:
            surface.blit(self._goal_text, self._goal_text_at)

    def _draw_paddle(
        self, surface: pygame.Surface, before: PaddleState, after: PaddleState, alpha: float,
        colour: Colour,
    ) -> None:
        x = lerp(before.x, after.x, alpha)
        y = lerp(before.y, after.y, alpha)
        pygame.draw.circle(surface, colour, (x, y), PADDLE_SHAPE.radius)
        if self.debug:
            self._debug_view.draw_paddle(surface, x, y)
