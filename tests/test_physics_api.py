import math
import unittest

from party.physics.body import Body, Circle, Polygon
from party.physics.world import PhysicsWorld

STEP: float = 1 / 60
SQUARE: tuple[tuple[float, float], ...] = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))


class ShapeTest(unittest.TestCase):
    def test_convex_polygons_are_accepted_either_way_round(self) -> None:
        Polygon(SQUARE)
        Polygon(tuple(reversed(SQUARE)))

    def test_bad_polygons_are_rejected(self) -> None:
        bad = {
            "too few points": ((0.0, 0.0), (1.0, 0.0)),
            "concave": ((0.0, 0.0), (2.0, 0.0), (1.0, 0.5), (2.0, 2.0), (0.0, 2.0)),
            "collinear": ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (2.0, 1.0)),
            "almost collinear": ((0.0, 0.0), (1.0, 0.0), (2.0, 1e-12), (2.0, 1.0)),
            "almost repeated": ((0.0, 0.0), (1.0, 0.0), (1.0 + 1e-13, 1e-13), (1.0, 1.0), (0.0, 1.0)),
            "star": ((0.0, 1.0), (0.588, -0.809), (-0.951, 0.309), (0.951, 0.309), (-0.588, -0.809)),
        }
        for name, points in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                Polygon(points)

    def test_non_positive_sizes_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Circle(0.0)
        with self.assertRaises(ValueError):
            Body(Circle(1.0), 0.0, 0.0, mass=0.0)


class BodyTest(unittest.TestCase):
    def test_restitution_outside_zero_to_one_is_rejected(self) -> None:
        for restitution in (-0.1, 1.1, math.nan):
            with self.subTest(restitution=restitution), self.assertRaises(ValueError):
                Body(Circle(1.0), 0.0, 0.0, restitution=restitution)

    def test_negative_or_not_finite_friction_is_rejected(self) -> None:
        for friction in (-1.0, math.inf, math.nan):
            with self.subTest(friction=friction), self.assertRaises(ValueError):
                Body(Circle(1.0), 0.0, 0.0, friction=friction)

    def test_inverse_mass_is_one_over_mass_and_zero_when_static(self) -> None:
        self.assertEqual(Body(Circle(1.0), 0.0, 0.0, mass=4.0).inverse_mass, 0.25)
        self.assertEqual(Body(Circle(1.0), 0.0, 0.0, mass=4.0, is_static=True).inverse_mass, 0.0)


class WorldTest(unittest.TestCase):
    def test_body_moves_by_velocity_times_dt(self) -> None:
        world = PhysicsWorld()
        body = Body(Circle(1.0), 10.0, 20.0, vx=120.0, vy=-60.0)
        world.add(body)
        for _ in range(60):
            world.step(STEP)
        self.assertAlmostEqual(body.x, 130.0)
        self.assertAlmostEqual(body.y, -40.0)

    def test_static_body_stays(self) -> None:
        world = PhysicsWorld()
        wall = Body(Polygon(SQUARE), 5.0, 5.0, vx=100.0, is_static=True)
        world.add(wall)
        world.step(STEP)
        self.assertEqual((wall.x, wall.y), (5.0, 5.0))

    def test_remove_takes_that_body_even_if_another_looks_the_same(self) -> None:
        world = PhysicsWorld()
        first = Body(Circle(1.0), 0.0, 0.0)
        twin = Body(Circle(1.0), 0.0, 0.0)
        world.add(first)
        world.add(twin)
        world.remove(twin)
        self.assertEqual(len(world.bodies), 1)
        self.assertIs(world.bodies[0], first)

    def test_adding_twice_or_removing_a_stranger_is_rejected(self) -> None:
        world = PhysicsWorld()
        body = Body(Circle(1.0), 0.0, 0.0)
        world.add(body)
        with self.assertRaises(ValueError):
            world.add(body)
        with self.assertRaises(ValueError):
            world.remove(Body(Circle(1.0), 0.0, 0.0))

    def test_dt_that_is_not_positive_and_finite_is_rejected(self) -> None:
        world = PhysicsWorld()
        for dt in (0.0, -STEP, math.inf, math.nan):
            with self.subTest(dt=dt), self.assertRaises(ValueError):
                world.step(dt)


if __name__ == "__main__":
    unittest.main()
