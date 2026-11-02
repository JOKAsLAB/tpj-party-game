import math
import unittest

from party.physics.body import Body, Circle, Compound, Polygon
from party.physics.world import PhysicsWorld

STEP: float = 1 / 60
SQUARE: tuple[tuple[float, float], ...] = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
RADIUS: float = 1.0
TOUCHING: float = 2 * RADIUS  # distance between the centres of two balls that just touch
BULLET_SPEED: float = 6000.0  # world units per second: 100 per step, far more than the wall is thick
THIN_WALL_HALF: float = 0.25
THIN_WALL: tuple[tuple[float, float], ...] = (
    (-THIN_WALL_HALF, -5.0), (THIN_WALL_HALF, -5.0), (THIN_WALL_HALF, 5.0), (-THIN_WALL_HALF, 5.0),
)


def _ball(
    x: float, y: float = 0.0, vx: float = 0.0, vy: float = 0.0, *,
    mass: float = 1.0, restitution: float = 1.0, is_static: bool = False,
) -> Body:
    return Body(Circle(RADIUS), x, y, vx, vy, mass=mass, restitution=restitution, is_static=is_static)


def _world(*bodies: Body) -> PhysicsWorld:
    world = PhysicsWorld()
    for body in bodies:
        world.add(body)
    return world


def _momentum(*bodies: Body) -> tuple[float, float]:
    return sum(b.mass * b.vx for b in bodies), sum(b.mass * b.vy for b in bodies)


def _kinetic_energy(*bodies: Body) -> float:
    return sum(b.mass * (b.vx * b.vx + b.vy * b.vy) / 2 for b in bodies)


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


class CompoundTest(unittest.TestCase):
    def test_parts_inside_the_hull_are_accepted(self) -> None:
        left = Polygon(((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)))
        right = Polygon(((1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)))
        Compound(Polygon(((0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0))), (left, right))

    def test_one_part_or_a_part_outside_the_hull_is_rejected(self) -> None:
        hull = Polygon(SQUARE)
        inside = Polygon(((0.0, 0.0), (0.5, 0.0), (0.5, 0.5)))
        outside = Polygon(((0.5, 0.5), (2.0, 0.5), (2.0, 2.0)))
        for name, parts in {"one part": (inside,), "part outside": (inside, outside)}.items():
            with self.subTest(name), self.assertRaises(ValueError):
                Compound(hull, parts)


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


class FrictionTest(unittest.TestCase):
    def test_friction_takes_the_same_speed_off_every_second_and_keeps_the_direction(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=30.0, vy=40.0, friction=10.0)
        world = _world(body)
        for _ in range(60):
            world.step(STEP)
        self.assertAlmostEqual(body.vx, 24.0)
        self.assertAlmostEqual(body.vy, 32.0)

    def test_friction_slows_the_body_before_it_moves(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=120.0, friction=60.0)
        _world(body).step(STEP)
        self.assertAlmostEqual(body.vx, 119.0)
        self.assertAlmostEqual(body.x, 119.0 * STEP)

    def test_friction_stops_the_body_instead_of_turning_it_back(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=1.0, friction=100.0)
        _world(body).step(STEP)
        self.assertEqual((body.vx, body.vy), (0.0, 0.0))
        self.assertEqual(body.x, 0.0)


class CollisionTest(unittest.TestCase):
    def test_equal_balls_swap_velocities_in_an_elastic_head_on_hit(self) -> None:
        left, right = _ball(0.0, vx=10.0), _ball(1.9, vx=-10.0)
        _world(left, right).step(STEP)
        self.assertAlmostEqual(left.vx, -10.0)
        self.assertAlmostEqual(right.vx, 10.0)

    def test_momentum_is_kept_whatever_the_masses_and_restitution(self) -> None:
        for restitution in (0.0, 0.5, 1.0):
            with self.subTest(restitution=restitution):
                light = _ball(0.0, vx=30.0, restitution=restitution)
                heavy = _ball(1.5, 1.0, mass=3.0, restitution=restitution)
                before = _momentum(light, heavy)
                contacts = _world(light, heavy).step(STEP)
                self.assertEqual(len(contacts), 1)
                after = _momentum(light, heavy)
                self.assertAlmostEqual(after[0], before[0])
                self.assertAlmostEqual(after[1], before[1])

    def test_an_elastic_hit_keeps_the_kinetic_energy(self) -> None:
        light, heavy = _ball(0.0, vx=30.0), _ball(1.5, 1.0, mass=3.0)
        before = _kinetic_energy(light, heavy)
        _world(light, heavy).step(STEP)
        self.assertAlmostEqual(_kinetic_energy(light, heavy), before)

    def test_a_hit_is_as_bouncy_as_the_less_bouncy_body(self) -> None:
        rubber, clay = _ball(0.0, vx=10.0, restitution=1.0), _ball(1.9, restitution=0.0)
        _world(rubber, clay).step(STEP)
        self.assertAlmostEqual(rubber.vx, 5.0)
        self.assertAlmostEqual(clay.vx, 5.0)

    def test_a_ball_bounces_off_a_static_ball_which_stays(self) -> None:
        ball, post = _ball(0.0, vx=10.0), _ball(1.9, is_static=True)
        _world(ball, post).step(STEP)
        self.assertAlmostEqual(ball.vx, -10.0)
        self.assertEqual((post.x, post.y, post.vx, post.vy), (1.9, 0.0, 0.0, 0.0))

    def test_the_overlap_is_undone_and_the_heavier_body_moves_less(self) -> None:
        light, heavy = _ball(0.0), _ball(1.0, mass=3.0)
        _world(light, heavy).step(STEP)
        self.assertAlmostEqual(light.x, -0.75)
        self.assertAlmostEqual(heavy.x, 1.25)
        self.assertAlmostEqual(heavy.x - light.x, TOUCHING)

    def test_bodies_already_moving_apart_get_no_impulse(self) -> None:
        left, right = _ball(0.0, vx=-5.0), _ball(1.0, vx=5.0)
        _world(left, right).step(STEP)
        self.assertEqual((left.vx, right.vx), (-5.0, 5.0))

    def test_step_returns_the_pair_with_the_normal_from_a_to_b_and_the_depth(self) -> None:
        a, b = _ball(0.0), _ball(0.6, 0.8)
        contacts = _world(a, b).step(STEP)
        self.assertEqual(len(contacts), 1)
        contact = contacts[0]
        self.assertIs(contact.a, a)
        self.assertIs(contact.b, b)
        self.assertAlmostEqual(contact.normal_x, 0.6)
        self.assertAlmostEqual(contact.normal_y, 0.8)
        self.assertAlmostEqual(contact.depth, TOUCHING - 1.0)

    def test_balls_on_the_same_spot_are_pushed_apart(self) -> None:
        a, b = _ball(3.0, 4.0), _ball(3.0, 4.0)
        _world(a, b).step(STEP)
        self.assertAlmostEqual(math.dist((a.x, a.y), (b.x, b.y)), TOUCHING)

    def test_balls_that_only_touch_or_are_apart_do_not_collide(self) -> None:
        for gap in (TOUCHING, TOUCHING + 1.0):
            with self.subTest(gap=gap):
                self.assertEqual(len(_world(_ball(0.0), _ball(gap)).step(STEP)), 0)

    def test_a_ball_bounces_off_a_static_polygon_wall(self) -> None:
        ball = _ball(0.95, vx=10.0)
        wall = Body(Polygon(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))), 3.0, 0.0, is_static=True)
        contacts = _world(ball, wall).step(STEP)
        self.assertEqual(len(contacts), 1)
        self.assertAlmostEqual(contacts[0].normal_x, 1.0)
        self.assertAlmostEqual(ball.vx, -10.0)
        self.assertAlmostEqual(ball.x, 2.0 - RADIUS)
        self.assertEqual((wall.x, wall.y), (3.0, 0.0))

    def test_a_fast_ball_bounces_off_a_wall_thinner_than_its_step(self) -> None:
        ball = _ball(0.0, vx=BULLET_SPEED)
        wall = Body(Polygon(THIN_WALL), 50.0, 0.0, is_static=True)
        world = _world(ball, wall)
        world.step(STEP)
        world.step(STEP)
        self.assertLess(ball.vx, 0.0)
        self.assertLess(ball.x, 50.0)

    def test_a_ball_stopped_by_its_time_of_impact_ends_the_step_touching(self) -> None:
        ball = _ball(0.0, vx=BULLET_SPEED)
        wall = Body(Polygon(THIN_WALL), 50.0, 0.0, is_static=True)
        contacts = _world(ball, wall).step(STEP)
        self.assertEqual(len(contacts), 1)
        self.assertAlmostEqual(ball.x, 50.0 - THIN_WALL_HALF - RADIUS)

    def test_static_bodies_never_collide_with_each_other(self) -> None:
        contacts = _world(_ball(0.0, is_static=True), _ball(1.0, is_static=True)).step(STEP)
        self.assertEqual(len(contacts), 0)


if __name__ == "__main__":
    unittest.main()
