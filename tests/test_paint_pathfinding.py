import heapq
import math
import random
import unittest

from party.minigames.paint.pathfinding import DIAGONAL, STRAIGHT, find_path, path_cost
from party.minigames.paint.state import CELLS, COLUMNS, ROWS

OPEN: bytes = bytes(CELLS)
RANDOM_GRIDS: int = 40  # small mazes compared with an exhaustive search, the same every run
WALL_SHARE: float = 0.25  # of the cells blocked in each of them


def _cell(column: int, row: int) -> int:
    return row * COLUMNS + column


def _with_walls(cells: list[int]) -> bytes:
    blocked = bytearray(CELLS)
    for cell in cells:
        blocked[cell] = 1
    return bytes(blocked)


def _dijkstra(blocked: bytes, start: int, goal: int) -> float:
    """The cheapest cost from start to goal, with the same moves and the same rule on corners as the
    A*, found the slow way, with no heuristic: what the A* must match."""
    best = {start: 0.0}
    queue = [(0.0, start)]
    while queue:
        cost, cell = heapq.heappop(queue)
        if cell == goal:
            return cost
        if cost > best[cell]:
            continue
        row, column = divmod(cell, COLUMNS)
        for d_row in (-1, 0, 1):
            for d_column in (-1, 0, 1):
                if d_row == d_column == 0:
                    continue
                next_row, next_column = row + d_row, column + d_column
                if not (0 <= next_row < ROWS and 0 <= next_column < COLUMNS):
                    continue
                nxt = _cell(next_column, next_row)
                if blocked[nxt]:
                    continue
                if d_row and d_column and (blocked[_cell(column + d_column, row)] or blocked[_cell(column, row + d_row)]):
                    continue
                step = DIAGONAL if d_row and d_column else STRAIGHT
                if cost + step < best.get(nxt, math.inf):
                    best[nxt] = cost + step
                    heapq.heappush(queue, (cost + step, nxt))
    return math.inf


class FindPathTest(unittest.TestCase):
    def test_a_straight_line_on_an_open_floor(self) -> None:
        path = find_path(OPEN, _cell(2, 5), _cell(8, 5))
        self.assertEqual(path, [_cell(column, 5) for column in range(2, 9)])

    def test_a_diagonal_costs_the_square_root_of_two(self) -> None:
        path = find_path(OPEN, _cell(0, 0), _cell(3, 3))
        assert path is not None
        self.assertEqual(len(path), 4)
        self.assertAlmostEqual(path_cost(path), 3 * math.sqrt(2))

    def test_the_start_is_the_goal(self) -> None:
        self.assertEqual(find_path(OPEN, _cell(4, 4), _cell(4, 4)), [_cell(4, 4)])

    def test_it_goes_round_a_wall(self) -> None:
        wall = [_cell(5, row) for row in range(0, 8)]  # a wall down column 5, open below row 7
        path = find_path(_with_walls(wall), _cell(2, 2), _cell(8, 2))
        assert path is not None
        self.assertFalse(set(path) & set(wall))
        self.assertGreater(max(cell // COLUMNS for cell in path), 7)  # it went below the wall
        self.assertAlmostEqual(path_cost(path), _dijkstra(_with_walls(wall), _cell(2, 2), _cell(8, 2)))

    def test_no_path_through_a_closed_wall(self) -> None:
        wall = [_cell(5, row) for row in range(ROWS)]
        self.assertIsNone(find_path(_with_walls(wall), _cell(2, 2), _cell(8, 2)))

    def test_a_blocked_goal_or_start_has_no_path(self) -> None:
        blocked = _with_walls([_cell(8, 2)])
        self.assertIsNone(find_path(blocked, _cell(2, 2), _cell(8, 2)))
        self.assertIsNone(find_path(blocked, _cell(8, 2), _cell(2, 2)))

    def test_it_never_cuts_a_corner(self) -> None:
        """Two cells touching only at a corner, with walls on both sides: a body could not squeeze through."""
        blocked = _with_walls([_cell(5, 4), _cell(4, 5)])
        path = find_path(blocked, _cell(4, 4), _cell(5, 5))
        assert path is not None
        for here, there in zip(path, path[1:]):
            row, column = divmod(here, COLUMNS)
            next_row, next_column = divmod(there, COLUMNS)
            if row != next_row and column != next_column:
                self.assertFalse(blocked[_cell(next_column, row)] or blocked[_cell(column, next_row)])

    def test_each_step_goes_to_a_neighbour(self) -> None:
        path = find_path(_with_walls([_cell(5, row) for row in range(0, 8)]), _cell(2, 2), _cell(8, 2))
        assert path is not None
        for here, there in zip(path, path[1:]):
            self.assertLessEqual(abs(here // COLUMNS - there // COLUMNS), 1)
            self.assertLessEqual(abs(here % COLUMNS - there % COLUMNS), 1)

    def test_its_paths_are_as_cheap_as_an_exhaustive_search(self) -> None:
        chance = random.Random(31)
        for maze in range(RANDOM_GRIDS):
            blocked = bytes(1 if chance.random() < WALL_SHARE else 0 for _ in range(CELLS))
            free = [cell for cell in range(CELLS) if not blocked[cell]]
            start, goal = chance.choice(free), chance.choice(free)
            path = find_path(blocked, start, goal)
            best = _dijkstra(blocked, start, goal)
            with self.subTest(maze=maze):
                if path is None:
                    self.assertEqual(best, math.inf)
                else:
                    self.assertEqual((path[0], path[-1]), (start, goal))
                    self.assertAlmostEqual(path_cost(path), best)
