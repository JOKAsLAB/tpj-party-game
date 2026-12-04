"""Draws the Pinta states with pygame. It reads states and never changes them."""

import math
from dataclasses import dataclass

import pygame

from party.core.interpolation import lerp
from party.core.loop import TICK_RATE
from party.minigames.paint.ai import AIPaths
from party.minigames.paint.arena import OPEN_SEED, Arena, generate_arena
from party.minigames.paint.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    CELL_SIZE,
    PICKUP_RADIUS,
    landing_point,
)
from party.minigames.paint.player import PLAYER_RADIUS
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.state import (
    CELLS,
    COLUMNS,
    FULL_CHARGE,
    INKS,
    ROWS,
    USUAL_SHOT,
    PaintState,
    PickupState,
    PlayerState,
)

Colour = tuple[int, int, int]

FLOOR_COLOUR: Colour = (40, 42, 48)
# as in the hockey: each player's colour in everything of theirs
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
PAINT_COLOURS: tuple[Colour, Colour, Colour] = (FLOOR_COLOUR, (150, 55, 55), (50, 100, 160))  # by the floor's byte


@dataclass(frozen=True, slots=True)
class PaintPalette:
    """The colours of the two seats in the Pinta: each player's, for the player, its aim and its
    balls, and each one's paint, a darker shade of it, by the floor's byte."""

    players: tuple[Colour, Colour]
    paints: tuple[Colour, Colour, Colour]


DEFAULT_PALETTE: PaintPalette = PaintPalette(PLAYER_COLOURS, PAINT_COLOURS)
# The palettes the menu's codes unlock (#40), by code. Each paint is about 0.65 of its player's
# colour, as the default's, and dark enough for the full-charge dot to stand out on it (WCAG).
PALETTES: dict[str, PaintPalette] = {
    "coral": PaintPalette(((255, 127, 80), (110, 120, 240)), (FLOOR_COLOUR, (166, 83, 52), (72, 78, 156))),
    "cobre": PaintPalette(((205, 120, 55), (160, 100, 230)), (FLOOR_COLOUR, (133, 78, 36), (104, 65, 150))),
    "ciano": PaintPalette(((50, 200, 230), (230, 70, 180)), (FLOOR_COLOUR, (33, 130, 150), (150, 46, 117))),
}
SPECKLE_SHADE: float = 0.75  # a speckle is the ink's colour this much darker
SPECKLE_RADIUS: int = 2  # pixels
# Where the speckles sit inside a cell's tile, in pixels from its corner; the centre stays the ink's colour.
SPECKLES: tuple[tuple[int, int], ...] = ((4, 5), (14, 3), (16, 14), (5, 15))
AIM_LENGTH: float = 14.0  # pixels the aim line goes past the player's edge
AIM_WIDTH: int = 3
TARGET_RADIUS: int = 10  # the ring where a charged shot would land
TARGET_WIDTH: int = 2
FULL_DOT_RADIUS: int = 4  # a full charge fills the middle of the target ring: a shape, not a colour, and still
FULL_DOT_COLOUR: Colour = (245, 245, 245)  # light: 3:1 or more against the bare floor and both paints (WCAG)
SHADOW_COLOUR: Colour = (15, 15, 18)
BALL_LIFT: float = 0.5  # pixels up the screen per unit of height: a view from above, tilted a little
DROP_RADIUS: int = 3  # pixels: a drop has no size in the rules, only a dot on the screen
SHOT_RING_GAP: int = 4  # pixels between a player and the ring of the kind of shot it picked up
SHOT_RING_WIDTH: int = 2
PICKUP_CORE: float = 0.5  # the inner part of a pick-up, as a share of its radius, in the floor's colour
BLOCK_COLOUR: Colour = (92, 96, 108)  # the arena's blocks: lighter than the floor, darker than any paint's edge
BLOCK_EDGE_COLOUR: Colour = (130, 135, 150)
BLOCK_EDGE_WIDTH: int = 2
CLOCK_SIZE: int = 56  # pixels: the default font's height for the seconds left
CLOCK_BOTTOM: int = 8  # pixels from the bottom of the screen
CLOCK_COLOUR: Colour = (245, 245, 245)
PATH_WIDTH: int = 3  # pixels: the debug view's line through the cells an AI plans to walk
GRID_COLOUR: Colour = (70, 74, 84)  # the debug view's lines between the cells


def ink_tile(byte: int, palette: PaintPalette = DEFAULT_PALETTE) -> pygame.Surface:
    """The picture of one cell of an ink: its colour in `palette`, with darker speckles on the
    painted ones, drawn by code. The bare floor has no speckles."""
    size = int(CELL_SIZE)
    tile = pygame.Surface((size, size))
    colour = palette.paints[byte]
    tile.fill(colour)
    if INKS[byte].owner is not None:
        speckle = tuple(int(channel * SPECKLE_SHADE) for channel in colour)
        for spot in SPECKLES:
            pygame.draw.circle(tile, speckle, spot, SPECKLE_RADIUS)
    return tile


class PaintRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): the players
    slide from the previous tick to the current one. The balls are drawn where the current tick has
    them: they come and go, so the same slot may hold another ball a tick later. A ball's shadow is
    where it is over the floor, the ball itself higher up the screen the higher it flies (ADR 0036);
    the drops of a splash are drawn the same way, smaller. A ball is as big as its kind of shot. A
    pick-up on the floor is a disc in its kind's colour, and a player holding a picked-up kind wears
    a ring of that colour.
    The floor is a surface kept from frame to frame: only the cells whose paint changed are drawn
    again, at most a splat's worth per tick, instead of 1200 every frame. Each cell is drawn with
    the tile of its ink, one tile per ink made once and shared by every cell of that ink (Flyweight,
    P4 pp.8-11). While a player charges, a ring marks where the shot would land, with a light dot
    in its middle once the charge is full, the picture of the sound of a full charge (ADR 0057).
    The clock shows the whole seconds left. With `debug` on, the grid of cells is drawn too.
    The colours of the seats come from a palette, which a code on the menu swaps (#40)."""

    __slots__ = (
        "debug", "_paths", "_palette", "_tiles", "_floor", "_shown", "_arena", "_font", "_clock", "_clock_seconds",
        "_clock_at",
    )

    def __init__(self, paths: AIPaths | None = None) -> None:
        """`paths` are the cells the AI plans to walk, which the debug view draws; none, no lines."""
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._paths: AIPaths | None = paths
        self._palette: PaintPalette = DEFAULT_PALETTE
        self._tiles: tuple[pygame.Surface, ...] = ()  # by the floor's byte, made by `use_palette`
        self._floor: pygame.Surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self._shown: bytes = bytes(CELLS)  # the floor `_floor` shows
        self.use_palette(DEFAULT_PALETTE)
        self._arena: Arena = generate_arena(OPEN_SEED)  # the last state's arena, made again only when its seed changes
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        self._font: pygame.font.Font = pygame.font.Font(None, CLOCK_SIZE)
        self._clock: pygame.Surface | None = None  # rendered again only when the second changes
        self._clock_seconds: int = -1
        self._clock_at: tuple[float, float] = (0.0, 0.0)

    @property
    def palette(self) -> PaintPalette:
        return self._palette

    def use_palette(self, palette: PaintPalette) -> None:
        """Draw with `palette` from the next frame on: one new tile per ink, and the floor bare
        again, so the next frame paints every painted cell with the new tiles. Only the drawing
        changes; the state, and the other PC's drawing, stay as they were."""
        self._palette = palette
        self._tiles = tuple(ink_tile(ink.byte, palette) for ink in INKS)
        self._floor.fill(FLOOR_COLOUR)
        self._shown = bytes(CELLS)

    def draw(self, surface: pygame.Surface, previous: PaintState, current: PaintState, alpha: float) -> None:
        self._paint_floor(current.floor)
        surface.blit(self._floor, (0, 0))
        self._draw_blocks(surface, current.seed)
        if self.debug:
            self._draw_grid(surface)
        if current.pickup is not None:
            self._draw_pickup(surface, current.pickup)
        colours = self._palette.players
        for ball in current.balls:
            radius = SHOTS.prototypes[ball.kind].ball_radius
            pygame.draw.circle(surface, SHADOW_COLOUR, (ball.x, ball.y), radius)
            pygame.draw.circle(surface, colours[ball.seat], (ball.x, ball.y - ball.z * BALL_LIFT), radius)
        for drop in current.drops:
            pygame.draw.circle(surface, SHADOW_COLOUR, (drop.x, drop.y), DROP_RADIUS)
            pygame.draw.circle(surface, colours[drop.seat], (drop.x, drop.y - drop.z * BALL_LIFT), DROP_RADIUS)
        for colour, before, after in zip(colours, previous.players, current.players):
            self._draw_player(surface, colour, before, after, alpha)
        self._draw_clock(surface, current.ticks_left)

    def _paint_floor(self, floor: bytes) -> None:
        """Fill again the cells whose paint is not the one shown. Comparing the two floors is one
        call in C; the loop over the cells runs only on a frame whose floor changed."""
        if floor == self._shown:
            return
        for cell, (shown, now) in enumerate(zip(self._shown, floor)):
            if shown != now:
                row, column = divmod(cell, COLUMNS)
                self._floor.blit(self._tiles[now], (column * CELL_SIZE, row * CELL_SIZE))
        self._shown = floor

    def _draw_player(
        self, surface: pygame.Surface, colour: Colour, before: PlayerState, after: PlayerState, alpha: float
    ) -> None:
        x, y = lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)
        reach = PLAYER_RADIUS + AIM_LENGTH
        tip = (x + reach * math.cos(after.aim), y + reach * math.sin(after.aim))
        pygame.draw.line(surface, colour, (x, y), tip, AIM_WIDTH)
        pygame.draw.circle(surface, colour, (x, y), PLAYER_RADIUS)
        if after.shot != USUAL_SHOT:
            ring = PLAYER_RADIUS + SHOT_RING_GAP
            pygame.draw.circle(surface, SHOTS.prototypes[after.shot].colour, (x, y), ring, SHOT_RING_WIDTH)
        if after.charge > 0.0 or self.debug:
            target_x, target_y = landing_point(after)
            target = (target_x + x - after.x, target_y + y - after.y)  # the ring slides with the player
            pygame.draw.circle(surface, colour, target, TARGET_RADIUS, TARGET_WIDTH)
            if after.charge >= FULL_CHARGE:
                pygame.draw.circle(surface, FULL_DOT_COLOUR, target, FULL_DOT_RADIUS)

    def _draw_blocks(self, surface: pygame.Surface, seed: int) -> None:
        """The blocks of the state's arena, made from its seed (ADR 0046): the state carries only the
        seed, and the same seed gives the same blocks. The arena is kept until the seed changes."""
        if seed != self._arena.seed:
            self._arena = generate_arena(seed)
        for block in self._arena.blocks:
            rect = (block.column * CELL_SIZE, block.row * CELL_SIZE, block.width * CELL_SIZE, block.height * CELL_SIZE)
            pygame.draw.rect(surface, BLOCK_COLOUR, rect)
            pygame.draw.rect(surface, BLOCK_EDGE_COLOUR, rect, BLOCK_EDGE_WIDTH)

    def _draw_pickup(self, surface: pygame.Surface, pickup: PickupState) -> None:
        """A disc in the colour of its kind, with a hole of the floor's colour: a ring on the floor."""
        centre = (pickup.x, pickup.y)
        pygame.draw.circle(surface, SHOTS.prototypes[pickup.kind].colour, centre, PICKUP_RADIUS)
        pygame.draw.circle(surface, FLOOR_COLOUR, centre, PICKUP_RADIUS * PICKUP_CORE)

    def _draw_clock(self, surface: pygame.Surface, ticks_left: int) -> None:
        """The whole seconds left, rounded up, so the clock reads 0 only when the time is up."""
        seconds = math.ceil(ticks_left / TICK_RATE)
        if seconds != self._clock_seconds or self._clock is None:
            self._clock = self._font.render(str(seconds), True, CLOCK_COLOUR)
            self._clock_seconds = seconds
            self._clock_at = (
                (ARENA_WIDTH - self._clock.get_width()) / 2, ARENA_HEIGHT - CLOCK_BOTTOM - self._clock.get_height(),
            )
        surface.blit(self._clock, self._clock_at)

    def _draw_grid(self, surface: pygame.Surface) -> None:
        """The lines between the cells, and the path each AI plans to walk (A*, P10 p.13) as a line
        through the centres of its cells, in its seat's colour."""
        for column in range(1, COLUMNS):
            x = column * CELL_SIZE
            pygame.draw.line(surface, GRID_COLOUR, (x, 0), (x, ARENA_HEIGHT))
        for row in range(1, ROWS):
            y = row * CELL_SIZE
            pygame.draw.line(surface, GRID_COLOUR, (0, y), (ARENA_WIDTH, y))
        if self._paths is None:
            return
        for colour, cells in zip(self._palette.players, self._paths.cells):
            if len(cells) > 1:
                points = [((cell % COLUMNS + 0.5) * CELL_SIZE, (cell // COLUMNS + 0.5) * CELL_SIZE) for cell in cells]
                pygame.draw.lines(surface, colour, False, points, PATH_WIDTH)
