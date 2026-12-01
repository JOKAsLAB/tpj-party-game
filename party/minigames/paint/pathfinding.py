"""A* on the Pinta's grid of cells: the cheapest way from one cell to another, round the blocks."""

import heapq
import math
from collections.abc import Sequence

from party.minigames.paint.state import COLUMNS, ROWS

STRAIGHT: float = 1.0  # the cost of a step to a cell beside, above or below
DIAGONAL: float = math.sqrt(2.0)  # the cost of a step to a corner cell: as far as it really is
# The eight neighbours of a cell, as (row step, column step).
STEPS: tuple[tuple[int, int], ...] = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))


def octile(cell: int, goal: int) -> float:
    """The heuristic: the cost from `cell` to `goal` if no block were in the way, with straight and
    diagonal steps. It never says more than the real cost, so A* still finds the cheapest path (an
    admissible heuristic)."""
    row, column = divmod(cell, COLUMNS)
    goal_row, goal_column = divmod(goal, COLUMNS)
    across, down = abs(column - goal_column), abs(row - goal_row)
    return STRAIGHT * (across + down) + (DIAGONAL - 2.0 * STRAIGHT) * min(across, down)


def path_cost(path: Sequence[int]) -> float:
    """What a path costs, step by step: STRAIGHT for a step beside, DIAGONAL for a step to a corner."""
    return sum(
        DIAGONAL if here // COLUMNS != there // COLUMNS and here % COLUMNS != there % COLUMNS else STRAIGHT
        for here, there in zip(path, path[1:])
    )


def find_path(blocked: bytes, start: int, goal: int) -> list[int] | None:
    """A* (P10 p.13): the cheapest path of cells from `start` to `goal`, both included, or None if
    there is none. `blocked` has a byte per cell, not 0 under a block. Each step goes to one of the
    eight neighbours; a diagonal step needs both cells beside it free, so the path never cuts the
    corner of a block, where a body could not pass. The cell to look at next is always the one with
    the least cost from the start plus the heuristic to the goal, f = g + h, kept in a heap."""
    if blocked[start] or blocked[goal]:
        return None
    best: dict[int, float] = {start: 0.0}  # g: the cheapest known cost from the start
    came_from: dict[int, int] = {}
    frontier: list[tuple[float, float, int]] = [(octile(start, goal), 0.0, start)]  # (f, g, cell)
    while frontier:
        _f, cost, cell = heapq.heappop(frontier)
        if cell == goal:
            path = [cell]
            while cell in came_from:
                cell = came_from[cell]
                path.append(cell)
            path.reverse()
            return path
        if cost > best[cell]:
            continue  # a cheaper way to this cell was found after this entry was pushed
        row, column = divmod(cell, COLUMNS)
        for d_row, d_column in STEPS:
            next_row, next_column = row + d_row, column + d_column
            if not (0 <= next_row < ROWS and 0 <= next_column < COLUMNS):
                continue
            nxt = next_row * COLUMNS + next_column
            if blocked[nxt]:
                continue
            diagonal = d_row != 0 and d_column != 0
            if diagonal and (blocked[row * COLUMNS + next_column] or blocked[next_row * COLUMNS + column]):
                continue
            step_cost = cost + (DIAGONAL if diagonal else STRAIGHT)
            if step_cost < best.get(nxt, math.inf):
                best[nxt] = step_cost
                came_from[nxt] = cell
                heapq.heappush(frontier, (step_cost + octile(nxt, goal), step_cost, nxt))
    return None
