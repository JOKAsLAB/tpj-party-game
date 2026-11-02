"""Hockey debug mode: the physics shapes drawn as the physics sees them, over the game."""

import pygame

from party.minigames.hockey.simulation import PADDLE_SHAPE, PUCK_RADIUS, STATIC_PIECES
from party.physics.body import Compound, Polygon
from party.physics.outline import Arrow, Corner, edge_normals, place

Colour = tuple[int, int, int]

HITBOX_COLOUR: Colour = (90, 255, 140)
HULL_COLOUR: Colour = (255, 210, 60)
NORMAL_COLOUR: Colour = (255, 90, 200)
VELOCITY_COLOUR: Colour = (90, 210, 255)
LINE_WIDTH: int = 1
NORMAL_LENGTH: float = 12.0  # world units: long enough to see, short enough not to clutter
VELOCITY_SECONDS: float = 0.1  # the velocity arrow ends where the puck will be this long from now


class HockeyDebugView:
    """Draws the hitboxes (each physics shape, outlined), the convex hull and the convex parts of
    the L (P6 pp.11-12), the outward edge normals that SAT tries (P6 p.15) and the puck's velocity.
    All of it comes from the geometry the physics uses, so what it shows is what collides. The
    static pieces never move, so their outlines and normals are worked out once."""

    __slots__ = ("_outlines", "_hulls", "_normals", "_paddle_normals")

    def __init__(self) -> None:
        self._outlines: list[list[Corner]] = []
        self._hulls: list[list[Corner]] = []
        self._normals: list[list[Arrow]] = []
        for shape, x, y in STATIC_PIECES:
            if isinstance(shape, Compound):
                self._hulls.append(_placed(shape.hull, x, y))
                for part in shape.parts:
                    self._add_static(part, x, y)
            else:
                self._add_static(shape, x, y)
        self._paddle_normals: list[Arrow] = _arrows(len(PADDLE_SHAPE.points))  # reused every frame

    def _add_static(self, polygon: Polygon, x: float, y: float) -> None:
        outline = _placed(polygon, x, y)
        normals = _arrows(len(outline))
        edge_normals(outline, NORMAL_LENGTH, normals)
        self._outlines.append(outline)
        self._normals.append(normals)

    def draw_static(self, surface: pygame.Surface) -> None:
        for hull in self._hulls:
            pygame.draw.polygon(surface, HULL_COLOUR, hull, LINE_WIDTH)
        for outline, normals in zip(self._outlines, self._normals):
            pygame.draw.polygon(surface, HITBOX_COLOUR, outline, LINE_WIDTH)
            _draw_arrows(surface, normals)

    def draw_paddle(self, surface: pygame.Surface, corners: list[Corner]) -> None:
        """The paddle as the renderer placed it this frame, with its edge normals."""
        pygame.draw.polygon(surface, HITBOX_COLOUR, corners, LINE_WIDTH)
        edge_normals(corners, NORMAL_LENGTH, self._paddle_normals)
        _draw_arrows(surface, self._paddle_normals)

    def draw_puck(self, surface: pygame.Surface, x: float, y: float, vx: float, vy: float) -> None:
        """The puck's outline and an arrow to where it will be in VELOCITY_SECONDS."""
        pygame.draw.circle(surface, HITBOX_COLOUR, (x, y), PUCK_RADIUS, LINE_WIDTH)
        ahead = (x + vx * VELOCITY_SECONDS, y + vy * VELOCITY_SECONDS)
        pygame.draw.line(surface, VELOCITY_COLOUR, (x, y), ahead, LINE_WIDTH)


def _placed(polygon: Polygon, x: float, y: float) -> list[Corner]:
    corners = [[0.0, 0.0] for _ in polygon.points]
    place(polygon.points, x, y, 0.0, corners)
    return corners


def _arrows(count: int) -> list[Arrow]:
    return [[0.0, 0.0, 0.0, 0.0] for _ in range(count)]


def _draw_arrows(surface: pygame.Surface, arrows: list[Arrow]) -> None:
    for from_x, from_y, to_x, to_y in arrows:
        pygame.draw.line(surface, NORMAL_COLOUR, (from_x, from_y), (to_x, to_y), LINE_WIDTH)
