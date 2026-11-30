"""The Flyweight of the Pinta's floor: the memory of three ways to keep the ink of 1200 cells, and
the time to draw the whole floor with and without the shared tiles.

Run from the repository root: python -m tools.measure_floor
"""

import math
import os
import time
import tracemalloc
from collections.abc import Callable

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # the floor is drawn off screen, with no window

import pygame

from party.minigames.paint.renderer import PAINT_COLOURS, SPECKLE_RADIUS, SPECKLE_SHADE, SPECKLES, ink_tile
from party.minigames.paint.simulation import CELL_SIZE
from party.minigames.paint.state import CELLS, COLUMNS, INKS, Ink, paint_of

REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
FLOORS: int = 200  # whole floors drawn in each repeat
NS_PER_US: int = 1_000
BYTES_PER_KIB: int = 1024


def _floor() -> bytearray:
    """A floor painted in stripes of the two seats and the bare floor, every ink in use."""
    return bytearray(paint_of(cell % 2) if cell % 3 else 0 for cell in range(CELLS))


def _pixels(surface: pygame.Surface) -> int:
    """Bytes the pixels of a surface take. They live in SDL's memory, which tracemalloc does not see."""
    return surface.get_width() * surface.get_height() * surface.get_bytesize()


def _held(make: Callable[[], object]) -> tuple[object, int]:
    """What `make` builds, and the bytes of Python memory it holds, as tracemalloc counts them."""
    tracemalloc.start()
    before, _ = tracemalloc.get_traced_memory()
    built = make()
    after, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return built, after - before


def _memory() -> dict[str, tuple[int, int]]:
    """Each way to keep the floor's ink: (bytes of Python objects, bytes of pixels)."""
    floor = _floor()
    results: dict[str, tuple[int, int]] = {}

    per_cell, held = _held(lambda: [(Ink(byte, INKS[byte].owner), ink_tile(byte)) for byte in floor])
    assert isinstance(per_cell, list)
    results["an Ink and a tile per cell"] = (held, sum(_pixels(tile) for _, tile in per_cell))

    tiles = tuple(ink_tile(ink.byte) for ink in INKS)
    shared = sum(_pixels(tile) for tile in tiles)
    _, held = _held(lambda: [INKS[byte] for byte in floor])
    results["a list of references to 3 Inks"] = (held, shared)
    _, held = _held(lambda: bytearray(floor))
    results["bytes, indices into 3 Inks (the game)"] = (held, shared)
    return results


def _fill(surface: pygame.Surface, floor: bytearray) -> None:
    """Each cell filled with its colour: the floor of #24, with no speckles."""
    size = CELL_SIZE
    for cell, byte in enumerate(floor):
        row, column = divmod(cell, COLUMNS)
        surface.fill(PAINT_COLOURS[byte], (column * size, row * size, size, size))


def _speckle(surface: pygame.Surface, floor: bytearray) -> None:
    """The same picture as the tiles, drawn again in each cell: no Flyweight."""
    size = CELL_SIZE
    for cell, byte in enumerate(floor):
        row, column = divmod(cell, COLUMNS)
        x, y = column * size, row * size
        colour = PAINT_COLOURS[byte]
        surface.fill(colour, (x, y, size, size))
        if INKS[byte].owner is not None:
            speckle = tuple(int(channel * SPECKLE_SHADE) for channel in colour)
            for spot_x, spot_y in SPECKLES:
                pygame.draw.circle(surface, speckle, (x + spot_x, y + spot_y), SPECKLE_RADIUS)


def _blit(surface: pygame.Surface, floor: bytearray, tiles: tuple[pygame.Surface, ...]) -> None:
    """Each cell drawn with the shared tile of its ink: the Flyweight."""
    size = CELL_SIZE
    for cell, byte in enumerate(floor):
        row, column = divmod(cell, COLUMNS)
        surface.blit(tiles[byte], (column * size, row * size))


def _floor_us(draw: Callable[[pygame.Surface, bytearray], None]) -> float:
    """Microseconds to draw the whole floor once, the fastest repeat."""
    surface = pygame.Surface((int(COLUMNS * CELL_SIZE), int(CELLS // COLUMNS * CELL_SIZE)))
    floor = _floor()
    best = math.inf
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for _ in range(FLOORS):
            draw(surface, floor)
        best = min(best, (time.perf_counter_ns() - started) / FLOORS / NS_PER_US)
    return best


def main() -> None:
    pygame.init()
    print(f"The ink of {CELLS} cells: Python objects and pixels")
    for way, (objects, pixels) in _memory().items():
        print(f"  {way:<40} {objects / BYTES_PER_KIB:8.1f} KiB objects {pixels / BYTES_PER_KIB:8.1f} KiB pixels")
    tiles = tuple(ink_tile(ink.byte) for ink in INKS)
    print(f"\nThe whole floor drawn once, the fastest of {REPEATS} x {FLOORS}:")
    print(f"  {'filled, no speckles (#24)':<40} {_floor_us(_fill):8.0f} us")
    print(f"  {'speckles drawn in each cell':<40} {_floor_us(_speckle):8.0f} us")
    print(f"  {'shared tiles (the game)':<40} {_floor_us(lambda s, f: _blit(s, f, tiles)):8.0f} us")


if __name__ == "__main__":
    main()
