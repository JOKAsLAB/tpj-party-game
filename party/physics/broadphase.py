"""Broad phase (P6 pp.4-8): boxes round the shapes (AABB) in a uniform grid, to find the pairs that
may touch without testing every pair. The narrow phase (collision.py) then checks only those."""

import math
from collections.abc import Iterator, Sequence

from party.physics.body import Circle, Compound, Shape

BOX_MARGIN: float = 1e-6  # world units round every shape's box: rounding must never drop a pair that touches
CELL_STRIDE: int = 1 << 32  # one cell row in a cell's number: rows never mix while |column| < 2**31


class UniformGrid:
    """Uniform grid (P6 pp.4-8). The space is cut into square cells of the same size. Each box
    (AABB, P6 pp.6-8) goes into every cell it covers, and only boxes that share a cell are tested
    against each other. With small things spread out, that is about O(n) instead of O(n²).

    It knows boxes, not bodies: the world adds its bodies' shapes with `add_shape`, and arrays of
    drops can add plain boxes with `add`. The boxes and the cells' lists are reused from one
    `find_pairs` to the next, so a step makes no new lists. The cells it has ever used are kept,
    which is fine in an arena."""

    __slots__ = (
        "_cell_size", "_count", "_min_x", "_min_y", "_max_x", "_max_y",
        "_cells", "_used", "_used_x", "_used_y", "_keys", "_first", "_second",
    )

    def __init__(self, cell_size: float) -> None:
        if not (math.isfinite(cell_size) and cell_size > 0):
            raise ValueError(f"cell size must be positive and finite, got {cell_size}")
        self._cell_size: float = cell_size
        self._count: int = 0
        self._min_x: list[float] = []
        self._min_y: list[float] = []
        self._max_x: list[float] = []
        self._max_y: list[float] = []
        self._cells: dict[int, list[int]] = {}  # cell number -> the boxes in it, by index
        self._used: list[int] = []  # the cells with boxes in them now, and their columns and rows
        self._used_x: list[int] = []
        self._used_y: list[int] = []
        self._keys: list[int] = []  # each pair as first × count + second, to sort them
        self._first: list[int] = []
        self._second: list[int] = []

    @property
    def cell_size(self) -> float:
        return self._cell_size

    @property
    def count(self) -> int:
        """How many boxes there are; `min_x` and the others may hold old ones past this."""
        return self._count

    @property
    def min_x(self) -> Sequence[float]:
        return self._min_x

    @property
    def min_y(self) -> Sequence[float]:
        return self._min_y

    @property
    def max_x(self) -> Sequence[float]:
        return self._max_x

    @property
    def max_y(self) -> Sequence[float]:
        return self._max_y

    @property
    def first(self) -> Sequence[int]:
        """The first box of each pair the last `find_pairs` found; `second` has the other."""
        return self._first

    @property
    def second(self) -> Sequence[int]:
        return self._second

    def clear(self) -> None:
        """Forget the boxes; the next one added is box 0 again."""
        self._count = 0

    def add(self, min_x: float, min_y: float, max_x: float, max_y: float) -> int:
        """Adds a box and returns its index: 0 for the first after `clear`, then 1, 2, ..."""
        if not (min_x <= max_x and min_y <= max_y):  # also false for a NaN
            raise ValueError(f"box must have min <= max, got ({min_x}, {min_y}, {max_x}, {max_y})")
        index = self._count
        if index == len(self._min_x):
            self._min_x.append(min_x)
            self._min_y.append(min_y)
            self._max_x.append(max_x)
            self._max_y.append(max_y)
        else:
            self._min_x[index] = min_x
            self._min_y[index] = min_y
            self._max_x[index] = max_x
            self._max_y[index] = max_y
        self._count = index + 1
        return index

    def add_shape(self, shape: Shape, x: float, y: float, angle: float, reach: float) -> int:
        """Adds the AABB (P6 pp.6-8) of `shape` at (x, y), turned by `angle`, grown by `reach` on
        every side: the smallest box with sides along the axes that holds the shape. A circle's is
        its centre plus or minus the radius; a polygon's, the lowest and highest of its turned
        corners; a concave shape's, its convex hull's. `reach` makes it hold everywhere the shape
        can get to in a step, for the time of impact."""
        margin = reach + BOX_MARGIN
        if isinstance(shape, Circle):
            half = shape.radius + margin
            return self.add(x - half, y - half, x + half, y + half)
        points = shape.hull.points if isinstance(shape, Compound) else shape.points
        cos, sin = math.cos(angle), math.sin(angle)
        low_x = low_y = math.inf
        high_x = high_y = -math.inf
        for local_x, local_y in points:
            corner_x = local_x * cos - local_y * sin  # the same turn as outline.place
            corner_y = local_x * sin + local_y * cos
            low_x = min(low_x, corner_x)
            high_x = max(high_x, corner_x)
            low_y = min(low_y, corner_y)
            high_y = max(high_y, corner_y)
        return self.add(x + low_x - margin, y + low_y - margin, x + high_x + margin, y + high_y + margin)

    def find_pairs(self) -> int:
        """The pairs of boxes that overlap, edges touching included, in `first` and `second`, in
        the order a double loop over the boxes would give them (first ascending, then second).
        Returns how many. Only boxes that share a cell are compared. A pair that shares
        several cells is kept only in one: the cell of the corner where the two boxes start to
        overlap, the larger of the two minimum x and the larger of the two minimum y. So no set of
        pairs seen is needed."""
        self._fill_cells()
        size = self._cell_size
        min_x, min_y, max_x, max_y = self._min_x, self._min_y, self._max_x, self._max_y
        count = self._count
        keys = self._keys
        keys.clear()
        cells = self._cells
        for key, column, row in zip(self._used, self._used_x, self._used_y):
            members = cells[key]
            size_here = len(members)
            for p in range(size_here - 1):
                i = members[p]
                i_min_x, i_min_y, i_max_x, i_max_y = min_x[i], min_y[i], max_x[i], max_y[i]
                for q in range(p + 1, size_here):
                    j = members[q]
                    if not (i_min_x <= max_x[j] and min_x[j] <= i_max_x
                            and i_min_y <= max_y[j] and min_y[j] <= i_max_y):
                        continue
                    if (math.floor(max(i_min_x, min_x[j]) / size) != column
                            or math.floor(max(i_min_y, min_y[j]) / size) != row):
                        continue  # this pair is kept in another cell
                    keys.append(i * count + j)  # members go in by index, so i < j
        keys.sort()
        first, second = self._first, self._second
        first.clear()
        second.clear()
        for key in keys:
            first.append(key // count)
            second.append(key % count)
        return len(keys)

    def occupied_cells(self) -> Iterator[tuple[int, int]]:
        """The (column, row) of each cell with a box in it at the last `find_pairs`; cell (c, r)
        goes from c × cell size to (c + 1) × cell size across, and the same down. For the debug
        view."""
        return zip(self._used_x, self._used_y)

    def _fill_cells(self) -> None:
        """Empties the cells used last time and puts each box, by index, into every cell it covers."""
        cells = self._cells
        for key in self._used:
            cells[key].clear()
        used, used_x, used_y = self._used, self._used_x, self._used_y
        used.clear()
        used_x.clear()
        used_y.clear()
        size = self._cell_size
        min_x, min_y, max_x, max_y = self._min_x, self._min_y, self._max_x, self._max_y
        for index in range(self._count):
            first_column = math.floor(min_x[index] / size)
            last_column = math.floor(max_x[index] / size)
            for row in range(math.floor(min_y[index] / size), math.floor(max_y[index] / size) + 1):
                for column in range(first_column, last_column + 1):
                    key = row * CELL_STRIDE + column
                    members = cells.get(key)
                    if members is None:
                        members = cells[key] = []
                    if not members:
                        used.append(key)
                        used_x.append(column)
                        used_y.append(row)
                    members.append(index)
