import unittest
from collections import deque

from party.minigames.paint.arena import (
    BLOCKS_PER_SIDE,
    CLEARANCE,
    MAX_SEED,
    MIN_GAP,
    OPEN_SEED,
    Block,
    cell_size,
    generate_arena,
)
from party.minigames.paint.player import PLAYER_RADIUS
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.simulation import CELL_SIZE, START
from party.minigames.paint.state import CELLS, COLUMNS, ROWS

SEEDS: range = range(1, 201)  # enough arenas to meet the rare cases, the same every run


def _distance_to_block(block: Block, x: float, y: float) -> float:
    left, top = block.column * CELL_SIZE, block.row * CELL_SIZE
    right, bottom = left + block.width * CELL_SIZE, top + block.height * CELL_SIZE
    dx = max(left - x, 0.0, x - right)
    dy = max(top - y, 0.0, y - bottom)
    return (dx * dx + dy * dy) ** 0.5


def _free_cells_reached(blocked: bytes) -> int:
    """How many free cells a flood fill from the first free one reaches, four neighbours at a time."""
    start = blocked.index(0)
    seen = {start}
    queue = deque([start])
    while queue:
        row, column = divmod(queue.popleft(), COLUMNS)
        for next_row, next_column in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
            cell = next_row * COLUMNS + next_column
            if 0 <= next_row < ROWS and 0 <= next_column < COLUMNS and not blocked[cell] and cell not in seen:
                seen.add(cell)
                queue.append(cell)
    return len(seen)


class GenerateArenaTest(unittest.TestCase):
    def test_the_same_seed_gives_the_same_arena(self) -> None:
        for seed in (1, 7, MAX_SEED):
            with self.subTest(seed=seed):
                self.assertEqual(generate_arena(seed), generate_arena(seed))

    def test_different_seeds_give_different_arenas(self) -> None:
        self.assertGreater(len({generate_arena(seed).blocks for seed in SEEDS}), len(SEEDS) * 9 // 10)

    def test_the_open_seed_has_no_blocks(self) -> None:
        arena = generate_arena(OPEN_SEED)
        self.assertEqual((arena.blocks, arena.blocked, arena.paintable), ((), bytes(CELLS), CELLS))

    def test_a_seed_out_of_32_bits_is_refused(self) -> None:
        for seed in (-1, MAX_SEED + 1):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                generate_arena(seed)

    def test_the_two_halves_mirror_each_other(self) -> None:
        for seed in SEEDS:
            blocks = set(generate_arena(seed).blocks)
            mirrored = {Block(COLUMNS - b.column - b.width, b.row, b.width, b.height) for b in blocks}
            with self.subTest(seed=seed):
                self.assertEqual(mirrored, blocks)
                self.assertEqual(len(blocks), 2 * BLOCKS_PER_SIDE)

    def test_blocks_keep_their_gap_from_each_other_and_from_the_edges(self) -> None:
        for seed in SEEDS:
            blocks = generate_arena(seed).blocks
            for index, block in enumerate(blocks):
                with self.subTest(seed=seed, block=block):
                    self.assertGreaterEqual(block.column, MIN_GAP)
                    self.assertGreaterEqual(block.row, MIN_GAP)
                    self.assertLessEqual(block.column + block.width, COLUMNS - MIN_GAP)
                    self.assertLessEqual(block.row + block.height, ROWS - MIN_GAP)
                    for other in blocks[index + 1:]:
                        apart = (
                            block.column + block.width + MIN_GAP <= other.column
                            or other.column + other.width + MIN_GAP <= block.column
                            or block.row + block.height + MIN_GAP <= other.row
                            or other.row + other.height + MIN_GAP <= block.row
                        )
                        self.assertTrue(apart, other)

    def test_the_gap_between_blocks_lets_a_player_through(self) -> None:
        self.assertGreater(MIN_GAP * CELL_SIZE, 2 * PLAYER_RADIUS)  # the cells follow the window, the player does not

    def test_the_starts_and_the_pick_up_spots_stay_clear(self) -> None:
        points = [(x, y) for x, y, _aim in START] + list(SHOTS.spots)
        for seed in SEEDS:
            for block in generate_arena(seed).blocks:
                for x, y in points:
                    with self.subTest(seed=seed, block=block, point=(x, y)):
                        self.assertGreaterEqual(_distance_to_block(block, x, y), CLEARANCE)

    def test_every_free_cell_is_reached_from_any_other(self) -> None:
        for seed in SEEDS:
            arena = generate_arena(seed)
            with self.subTest(seed=seed):
                self.assertEqual(_free_cells_reached(arena.blocked), arena.paintable)

    def test_the_blocked_cells_are_the_blocks_cells(self) -> None:
        arena = generate_arena(1)
        cells = {
            (block.row + row) * COLUMNS + block.column + column
            for block in arena.blocks for row in range(block.height) for column in range(block.width)
        }
        self.assertEqual({cell for cell, blocked in enumerate(arena.blocked) if blocked}, cells)
        self.assertEqual(arena.paintable, CELLS - len(cells))


class CellSizeTest(unittest.TestCase):
    def test_the_grid_fills_the_window_with_square_cells(self) -> None:
        self.assertEqual(cell_size(800, 600), 20.0)
        self.assertEqual(cell_size(1000, 750), 25.0)

    def test_a_window_with_no_square_cells_of_whole_pixels_stops_the_game(self) -> None:
        for width, height in ((1280, 720), (810, 600), (800, 610), (0, 0)):
            with self.subTest(width=width, height=height), self.assertRaises(ValueError):
                cell_size(width, height)
