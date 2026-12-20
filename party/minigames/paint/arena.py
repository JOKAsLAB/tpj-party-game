"""The Pinta's arena: its size, where the players start, and the blocks a seed puts on the floor."""

import math
import random
from dataclasses import dataclass

from party.core.window import WINDOW_HEIGHT, WINDOW_WIDTH
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.state import CELLS, COLUMNS, MAX_SEED, OPEN_SEED, ROWS


def cell_size(width: int, height: int) -> float:
    """The side of a floor cell, in world units, for the COLUMNS x ROWS grid to fill a window of this
    size exactly. The grid is the state's format, a byte per cell on the network, so the cells follow
    the window and the bytes stay. A window the grid cannot fill with square cells of whole pixels
    stops the game while it loads, instead of a floor cut short or a strip with no cells."""
    size, left_over = divmod(width, COLUMNS)
    if size < 1 or left_over or size * ROWS != height:
        raise ValueError(f"a {COLUMNS} x {ROWS} grid has no square cells of whole pixels in a {width} x {height} window")
    return float(size)


CELL_SIZE: float = cell_size(WINDOW_WIDTH, WINDOW_HEIGHT)  # world units per cell of the floor's grid: 20
ARENA_WIDTH: float = COLUMNS * CELL_SIZE  # the window's: the floor fills it
ARENA_HEIGHT: float = ROWS * CELL_SIZE
# Where each seat starts, and where it aims: x, y and the angle (radians, clockwise on screen from the right).
START: tuple[tuple[float, float, float], tuple[float, float, float]] = (
    (ARENA_WIDTH / 4, ARENA_HEIGHT / 2, 0.0),
    (ARENA_WIDTH * 3 / 4, ARENA_HEIGHT / 2, math.pi),
)
BLOCKS_PER_SIDE: int = 3  # each one has its mirror on the other side
MIN_BLOCK_CELLS: int = 2  # a block's width or height, in cells
MAX_BLOCK_CELLS: int = 4
MIN_GAP: int = 2  # cells between two blocks, and between a block and an edge: 40 units, wider than a player
CLEARANCE: float = 60.0  # world units from a block to a start or a pick-up spot: room for a player to stand
MAX_TRIES: int = 200  # blocks tried for one side; a seed that places fewer has fewer blocks, the same every time
HALF_COLUMNS: int = COLUMNS // 2  # the mirror runs between columns HALF_COLUMNS - 1 and HALF_COLUMNS


@dataclass(frozen=True, slots=True)
class Block:
    """A rectangle of whole cells: its top left cell and its size in cells."""

    column: int
    row: int
    width: int
    height: int

    def mirrored(self) -> "Block":
        """The same block on the other side of the arena's middle line."""
        return Block(COLUMNS - self.column - self.width, self.row, self.width, self.height)

    def apart_from(self, other: "Block") -> bool:
        """At least MIN_GAP cells between the two, across or down."""
        return (
            self.column + self.width + MIN_GAP <= other.column
            or other.column + other.width + MIN_GAP <= self.column
            or self.row + self.height + MIN_GAP <= other.row
            or other.row + other.height + MIN_GAP <= self.row
        )

    def distance_to(self, x: float, y: float) -> float:
        """World units from the point (x, y) to the nearest point of the block; 0 inside it."""
        left, top = self.column * CELL_SIZE, self.row * CELL_SIZE
        dx = max(left - x, 0.0, x - (left + self.width * CELL_SIZE))
        dy = max(top - y, 0.0, y - (top + self.height * CELL_SIZE))
        return math.hypot(dx, dy)


@dataclass(frozen=True, slots=True)
class Arena:
    """What a seed gives: the blocks, a byte per cell of the floor (1 under a block, 0 free) and how
    many cells can be painted."""

    seed: int
    blocks: tuple[Block, ...]
    blocked: bytes
    paintable: int


def _clear(block: Block) -> bool:
    """Far enough from the starts and from the pick-up spots for a player to stand there."""
    points = [(x, y) for x, y, _aim in START] + list(SHOTS.spots)
    return all(block.distance_to(x, y) >= CLEARANCE for x, y in points)


def generate_arena(seed: int) -> Arena:
    """Procedural generation (PCG, P10): the same seed gives the same arena, on any PC, so only the
    seed has to travel. A random generator started from the seed tries blocks for the left half,
    each a rectangle of whole cells, and keeps the ones that stay MIN_GAP cells from the edges, from
    the middle line and from the blocks kept before, and CLEARANCE from the starts and the pick-up
    spots; each block kept gets its mirror on the right, so the arena is as fair to both seats.
    With every gap wider than a player, no block can close off a part of the floor. OPEN_SEED gives
    the arena with no blocks (ADR 0046)."""
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(f"a seed must be in [0, {MAX_SEED}], got {seed}")
    left: list[Block] = []
    if seed != OPEN_SEED:
        chance = random.Random(seed)
        for _ in range(MAX_TRIES):
            if len(left) == BLOCKS_PER_SIDE:
                break
            width = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            height = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            # the right edge stays MIN_GAP / 2 from the middle line, so a block and its mirror keep MIN_GAP
            column = chance.randint(MIN_GAP, HALF_COLUMNS - MIN_GAP // 2 - width)
            row = chance.randint(MIN_GAP, ROWS - MIN_GAP - height)
            block = Block(column, row, width, height)
            if _clear(block) and all(block.apart_from(kept) for kept in left):
                left.append(block)
    blocks = tuple(left) + tuple(block.mirrored() for block in left)
    blocked = bytearray(CELLS)
    for block in blocks:
        for row in range(block.row, block.row + block.height):
            start = row * COLUMNS + block.column
            blocked[start:start + block.width] = b"\x01" * block.width
    return Arena(seed, blocks, bytes(blocked), CELLS - sum(blocked))
