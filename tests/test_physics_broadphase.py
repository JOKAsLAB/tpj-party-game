import math
import random
import unittest

from party.physics.body import Body, Circle, Polygon
from party.physics.broadphase import BOX_MARGIN, UniformGrid
from party.physics.collision import collide
from party.physics.concave import make_compound
from party.physics.world import PhysicsWorld

CELL: float = 10.0
SEEDS: range = range(20)
RANDOM_BOXES: int = 60
SPREAD: float = 200.0  # world units: the random boxes fall in a square this wide, round the origin
LARGEST_BOX: float = 60.0  # world units: up to six cells wide, so boxes share several cells
CELL_SIZES: tuple[float, ...] = (1.0, 7.5, CELL, 64.0, 1000.0)  # far smaller than the boxes, to far larger
RANDOM_BODIES: int = 40
ARENA: float = 300.0  # world units: the random bodies fall in a square this wide
STEP: float = 1 / 60
BULLET_SPEED: float = 6000.0  # world units per second: 100 per step, ten cells
PLACES: int = 9


def _brute_force(boxes: list[tuple[float, float, float, float]]) -> list[tuple[int, int]]:
    """Every pair whose boxes overlap, edges touching included, in the order of a double loop."""
    pairs = []
    for i, (a_min_x, a_min_y, a_max_x, a_max_y) in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b_min_x, b_min_y, b_max_x, b_max_y = boxes[j]
            if a_min_x <= b_max_x and b_min_x <= a_max_x and a_min_y <= b_max_y and b_min_y <= a_max_y:
                pairs.append((i, j))
    return pairs


def _random_boxes(seed: int) -> list[tuple[float, float, float, float]]:
    rng = random.Random(seed)
    boxes = []
    for _ in range(RANDOM_BOXES):
        x = rng.uniform(-SPREAD / 2, SPREAD / 2)
        y = rng.uniform(-SPREAD / 2, SPREAD / 2)
        boxes.append((x, y, x + rng.uniform(0.0, LARGEST_BOX), y + rng.uniform(0.0, LARGEST_BOX)))
    return boxes


def _pairs(grid: UniformGrid, boxes: list[tuple[float, float, float, float]]) -> list[tuple[int, int]]:
    grid.clear()
    for box in boxes:
        grid.add(*box)
    count = grid.find_pairs()
    return list(zip(grid.first[:count], grid.second[:count]))


def _box(grid: UniformGrid) -> tuple[float, float, float, float]:
    """The first box in the grid, as (min x, min y, max x, max y)."""
    return grid.min_x[0], grid.min_y[0], grid.max_x[0], grid.max_y[0]


class UniformGridTest(unittest.TestCase):
    def test_the_cell_size_must_be_positive_and_finite(self) -> None:
        for size in (0.0, -1.0, math.inf, math.nan):
            with self.subTest(size=size), self.assertRaises(ValueError):
                UniformGrid(size)

    def test_a_box_inside_out_or_not_a_number_is_rejected(self) -> None:
        grid = UniformGrid(CELL)
        for box in ((1.0, 0.0, 0.0, 1.0), (0.0, 1.0, 1.0, 0.0), (math.nan, 0.0, 1.0, 1.0)):
            with self.subTest(box=box), self.assertRaises(ValueError):
                grid.add(*box)

    def test_add_numbers_the_boxes_from_zero(self) -> None:
        grid = UniformGrid(CELL)
        self.assertEqual([grid.add(0.0, 0.0, 1.0, 1.0) for _ in range(3)], [0, 1, 2])
        self.assertEqual(grid.count, 3)
        grid.clear()
        self.assertEqual(grid.count, 0)

    def test_two_overlapping_boxes_are_a_pair(self) -> None:
        self.assertEqual(_pairs(UniformGrid(CELL), [(0, 0, 4, 4), (2, 2, 6, 6)]), [(0, 1)])

    def test_boxes_far_apart_are_not_a_pair(self) -> None:
        self.assertEqual(_pairs(UniformGrid(CELL), [(0, 0, 4, 4), (500, 500, 504, 504)]), [])

    def test_boxes_in_the_same_cell_that_do_not_overlap_are_not_a_pair(self) -> None:
        self.assertEqual(_pairs(UniformGrid(CELL), [(0, 0, 2, 2), (5, 5, 8, 8)]), [])

    def test_boxes_whose_edges_touch_are_a_pair(self) -> None:
        self.assertEqual(_pairs(UniformGrid(CELL), [(0, 0, 4, 4), (4, 0, 8, 4)]), [(0, 1)])

    def test_a_pair_that_shares_many_cells_is_found_once(self) -> None:
        self.assertEqual(_pairs(UniformGrid(CELL), [(0, 0, 95, 95), (5, 5, 90, 90)]), [(0, 1)])

    def test_negative_coordinates_have_their_own_cells(self) -> None:
        boxes = [(-15, -15, -12, -12), (12, 12, 15, 15), (-14, -14, -11, -11)]
        self.assertEqual(_pairs(UniformGrid(CELL), boxes), [(0, 2)])

    def test_the_pairs_come_in_the_order_of_a_double_loop(self) -> None:
        boxes = [(0, 0, 50, 50), (40, 40, 45, 45), (1, 1, 2, 2), (44, 44, 60, 60)]
        self.assertEqual(_pairs(UniformGrid(CELL), boxes), [(0, 1), (0, 2), (0, 3), (1, 3)])

    def test_it_finds_the_same_pairs_as_testing_every_pair(self) -> None:
        for size in CELL_SIZES:
            grid = UniformGrid(size)  # one grid for all the seeds: what it kept must not leak
            for seed in SEEDS:
                boxes = _random_boxes(seed)
                with self.subTest(cell_size=size, seed=seed):
                    self.assertEqual(_pairs(grid, boxes), _brute_force(boxes))

    def test_clear_forgets_the_boxes(self) -> None:
        grid = UniformGrid(CELL)
        _pairs(grid, [(0, 0, 4, 4), (2, 2, 6, 6)])
        grid.clear()
        grid.add(0, 0, 4, 4)
        self.assertEqual(grid.find_pairs(), 0)

    def test_the_occupied_cells_are_those_the_boxes_cover(self) -> None:
        grid = UniformGrid(CELL)
        grid.add(-5, 2, 12, 8)
        grid.add(31, 31, 32, 32)
        grid.find_pairs()
        self.assertEqual(sorted(grid.occupied_cells()), [(-1, 0), (0, 0), (1, 0), (3, 3)])


class ShapeBoxTest(unittest.TestCase):
    def assertBox(self, actual: tuple[float, ...], expected: tuple[float, ...]) -> None:
        for got, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(got, want, places=PLACES)

    def test_a_circle_is_boxed_by_its_radius(self) -> None:
        grid = UniformGrid(CELL)
        grid.add_shape(Circle(3.0), 10.0, 20.0, 0.0, 0.0)
        self.assertBox(_box(grid), (7 - BOX_MARGIN, 17 - BOX_MARGIN, 13 + BOX_MARGIN, 23 + BOX_MARGIN))

    def test_a_turned_polygon_is_boxed_by_its_turned_corners(self) -> None:
        grid = UniformGrid(CELL)
        square = Polygon(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)))
        grid.add_shape(square, 5.0, 5.0, math.pi / 4, 0.0)
        half = math.sqrt(2.0) + BOX_MARGIN
        self.assertBox(_box(grid), (5 - half, 5 - half, 5 + half, 5 + half))

    def test_a_compound_is_boxed_by_its_hull(self) -> None:
        grid = UniformGrid(CELL)
        l_piece = make_compound(((0.0, 0.0), (2.0, 0.0), (2.0, 4.0), (6.0, 4.0), (6.0, 6.0), (0.0, 6.0)))
        grid.add_shape(l_piece, 0.0, 0.0, 0.0, 0.0)
        self.assertBox(_box(grid), (-BOX_MARGIN, -BOX_MARGIN, 6 + BOX_MARGIN, 6 + BOX_MARGIN))

    def test_the_reach_grows_the_box_on_every_side(self) -> None:
        grid = UniformGrid(CELL)
        grid.add_shape(Circle(1.0), 0.0, 0.0, 0.0, 5.0)
        self.assertBox(_box(grid), (-6 - BOX_MARGIN, -6 - BOX_MARGIN, 6 + BOX_MARGIN, 6 + BOX_MARGIN))


def _random_world(seed: int) -> PhysicsWorld:
    """Circles, turned polygons and static walls scattered so that some overlap, standing still."""
    rng = random.Random(seed)
    world = PhysicsWorld()
    for _ in range(RANDOM_BODIES):
        x, y = rng.uniform(0.0, ARENA), rng.uniform(0.0, ARENA)
        if rng.random() < 0.5:
            shape: Circle | Polygon = Circle(rng.uniform(2.0, 30.0))
        else:
            width, height = rng.uniform(2.0, 60.0), rng.uniform(2.0, 20.0)
            shape = Polygon(((0.0, 0.0), (width, 0.0), (width, height), (0.0, height)))
        world.add(Body(shape, x, y, angle=rng.uniform(0.0, math.tau), is_static=rng.random() < 0.3))
    return world


class WorldBroadPhaseTest(unittest.TestCase):
    def test_the_world_finds_every_contact_in_the_order_of_a_double_loop(self) -> None:
        for seed in SEEDS:
            world = _random_world(seed)
            bodies = list(world.bodies)
            expected = []
            for i, a in enumerate(bodies):
                for b in bodies[i + 1:]:
                    hit = None if a.is_static and b.is_static else collide(a, b)
                    if hit is not None:
                        expected.append((a, b, hit))
            with self.subTest(seed=seed):
                self.assertGreater(len(expected), 0)
                contacts = world.step(STEP)
                self.assertEqual([(c.a, c.b) for c in contacts], [(a, b) for a, b, _ in expected])
                for contact, (_, _, hit) in zip(contacts, expected):
                    self.assertEqual((contact.normal_x, contact.normal_y, contact.depth), hit)

    def test_a_bullet_does_not_pass_through_a_wall_ten_cells_away(self) -> None:
        world = PhysicsWorld()
        bullet = Body(Circle(1.0), 0.0, 0.0, BULLET_SPEED, 0.0)
        wall = Body(Polygon(((0.0, -50.0), (4.0, -50.0), (4.0, 50.0), (0.0, 50.0))), 90.0, 0.0, is_static=True)
        for body in (bullet, wall, Body(Circle(1.0), 0.0, 300.0), Body(Circle(1.0), 300.0, 0.0)):
            world.add(body)
        world.step(STEP)
        self.assertLess(bullet.x, wall.x)

    def test_two_bullets_meeting_head_on_stop_at_their_impact(self) -> None:
        world = PhysicsWorld()
        left = Body(Circle(1.0), 0.0, 0.0, BULLET_SPEED, 0.0)
        right = Body(Circle(1.0), 150.0, 0.0, -BULLET_SPEED, 0.0)
        world.add(left)
        world.add(right)
        world.step(STEP)
        self.assertLess(left.x, right.x)


if __name__ == "__main__":
    unittest.main()
