"""Hockey debug mode: the physics shapes drawn as the physics sees them, over the game."""

import pygame

from party.minigames.hockey.data import Colour
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.simulation import PADDLE_SHAPE, POWERUP_RADIUS, PUCK_RADIUS, WALLS
from party.minigames.hockey.state import HockeyState
from party.physics.body import Circle, Compound, Polygon
from party.physics.broadphase import UniformGrid
from party.physics.outline import Arrow, Corner, edge_normals, place
from party.physics.world import CELL_SIZE

BOX_COLOUR: Colour = (255, 150, 60)
CELL_COLOUR: Colour = (70, 90, 120)
HITBOX_COLOUR: Colour = (90, 255, 140)
HULL_COLOUR: Colour = (255, 210, 60)
NORMAL_COLOUR: Colour = (255, 90, 200)
VELOCITY_COLOUR: Colour = (90, 210, 255)
LINE_WIDTH: int = 1
NORMAL_LENGTH: float = 12.0  # world units: long enough to see, short enough not to clutter
VELOCITY_SECONDS: float = 0.1  # the velocity arrow ends where the puck will be this long from now
PUCK_SHAPE: Circle = Circle(PUCK_RADIUS)


class HockeyDebugView:
    """Draws the hitboxes (each physics shape, outlined), the convex hull and the convex parts of
    the L (P6 pp.11-12), the outward edge normals that SAT tries (P6 p.15), the puck's velocity,
    and the broad phase: each box (AABB) and the cells of the uniform grid that hold one (P6
    pp.4-8). All of it comes from the geometry the physics uses, so what it shows is what
    collides. The static pieces never move, so their outlines and normals are worked out once."""

    __slots__ = ("_outlines", "_hulls", "_normals", "_grid")

    def __init__(self) -> None:
        self._grid: UniformGrid = UniformGrid(CELL_SIZE)  # the physics world's cell size
        self._outlines: list[list[Corner]] = []
        self._hulls: list[list[Corner]] = []
        self._normals: list[list[Arrow]] = []
        for wall, x, y in WALLS:
            self._add_static(wall, x, y, 0.0)
        for obstacle in ARENA_OBSTACLES:
            shape, x, y, angle = obstacle.kind.shape, obstacle.x, obstacle.y, obstacle.angle
            if isinstance(shape, Compound):
                self._hulls.append(_placed(shape.hull, x, y, angle))
                for part in shape.parts:
                    self._add_static(part, x, y, angle)
            else:
                self._add_static(shape, x, y, angle)

    def _add_static(self, polygon: Polygon, x: float, y: float, angle: float) -> None:
        outline = _placed(polygon, x, y, angle)
        normals = _arrows(len(outline))
        edge_normals(outline, NORMAL_LENGTH, normals)
        self._outlines.append(outline)
        self._normals.append(normals)

    def draw_broad_phase(self, surface: pygame.Surface, state: HockeyState) -> None:
        """The broad phase as the physics sees it when it looks for contacts on this tick (P6
        pp.4-8): the cells of the uniform grid that hold a box, and each body's box (AABB). Only
        bodies whose boxes share a cell go on to the narrow phase. The bodies are where the tick
        left them, not where the frame draws them between two ticks."""
        grid = self._grid
        grid.clear()
        for wall, x, y in WALLS:
            grid.add_shape(wall, x, y, 0.0, 0.0)
        for obstacle in ARENA_OBSTACLES:
            grid.add_shape(obstacle.kind.shape, obstacle.x, obstacle.y, obstacle.angle, 0.0)
        grid.add_shape(PUCK_SHAPE, state.puck.x, state.puck.y, 0.0, 0.0)
        for paddle in state.paddles:
            grid.add_shape(PADDLE_SHAPE, paddle.x, paddle.y, 0.0, 0.0)
        grid.find_pairs()
        size = grid.cell_size
        for column, row in grid.occupied_cells():
            pygame.draw.rect(surface, CELL_COLOUR, (column * size, row * size, size, size), LINE_WIDTH)
        min_x, min_y, max_x, max_y = grid.min_x, grid.min_y, grid.max_x, grid.max_y
        for i in range(grid.count):
            box = (min_x[i], min_y[i], max_x[i] - min_x[i], max_y[i] - min_y[i])
            pygame.draw.rect(surface, BOX_COLOUR, box, LINE_WIDTH)

    def draw_static(self, surface: pygame.Surface) -> None:
        for hull in self._hulls:
            pygame.draw.polygon(surface, HULL_COLOUR, hull, LINE_WIDTH)
        for outline, normals in zip(self._outlines, self._normals):
            pygame.draw.polygon(surface, HITBOX_COLOUR, outline, LINE_WIDTH)
            _draw_arrows(surface, normals)

    def draw_paddle(self, surface: pygame.Surface, x: float, y: float) -> None:
        """The paddle's outline where the renderer put it this frame. A circle has no edges, so no
        edge normals: against a polygon, the normal comes from the polygon's closest point to the
        centre (collision.py)."""
        pygame.draw.circle(surface, HITBOX_COLOUR, (x, y), PADDLE_SHAPE.radius, LINE_WIDTH)

    def draw_powerup(self, surface: pygame.Surface, centre: tuple[float, float]) -> None:
        """Where the puck takes the power-up: its centre within the two radii added together."""
        pygame.draw.circle(surface, HITBOX_COLOUR, centre, POWERUP_RADIUS + PUCK_RADIUS, LINE_WIDTH)

    def draw_puck(self, surface: pygame.Surface, x: float, y: float, vx: float, vy: float) -> None:
        """The puck's outline and an arrow to where it will be in VELOCITY_SECONDS."""
        pygame.draw.circle(surface, HITBOX_COLOUR, (x, y), PUCK_RADIUS, LINE_WIDTH)
        ahead = (x + vx * VELOCITY_SECONDS, y + vy * VELOCITY_SECONDS)
        pygame.draw.line(surface, VELOCITY_COLOUR, (x, y), ahead, LINE_WIDTH)


def _placed(polygon: Polygon, x: float, y: float, angle: float) -> list[Corner]:
    corners = [[0.0, 0.0] for _ in polygon.points]
    place(polygon.points, x, y, angle, corners)
    return corners


def _arrows(count: int) -> list[Arrow]:
    return [[0.0, 0.0, 0.0, 0.0] for _ in range(count)]


def _draw_arrows(surface: pygame.Surface, arrows: list[Arrow]) -> None:
    for from_x, from_y, to_x, to_y in arrows:
        pygame.draw.line(surface, NORMAL_COLOUR, (from_x, from_y), (to_x, to_y), LINE_WIDTH)
