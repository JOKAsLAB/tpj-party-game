import math
import unittest

from party.physics.body import Body, Circle
from party.physics.world import GRAVITY, Contact, PhysicsWorld, time_to_land

STEP: float = 1 / 60
RADIUS: float = 1.0
TOUCHING: float = 2 * RADIUS  # distance between the centres of two balls that just touch
LAUNCH_SPEED: float = 500.0  # world units per second up: a little over a second in the air
SIDE_SPEED: float = 60.0  # world units per second: one unit per step
FRICTION: float = 100.0  # world units per second per second
BULLET_SPEED: float = 6000.0  # world units per second: 100 per step
HIGH: float = 1000.0  # world units: over a second to fall from here
PLACES: int = 9  # decimal places: the prediction and the flight agree to the rounding
ROUNDING: float = 1e-9  # world units: how much the separation of two bodies may miss by
MAX_STEPS: int = 10_000  # a flight longer than this is a bug


def _ball(
    x: float = 0.0, y: float = 0.0, vx: float = 0.0, vy: float = 0.0, *,
    z: float = 0.0, vz: float = 0.0, friction: float = 0.0,
) -> Body:
    return Body(Circle(RADIUS), x, y, vx, vy, friction=friction, z=z, vz=vz)


def _world(*bodies: Body) -> PhysicsWorld:
    world = PhysicsWorld()
    for body in bodies:
        world.add(body)
    return world


def _fly(world: PhysicsWorld, body: Body, dt: float = STEP) -> int:
    """Steps the world until `body` lands; returns how many steps that took."""
    for steps in range(1, MAX_STEPS + 1):
        world.step(dt)
        if body in world.landings:
            return steps
    raise AssertionError("the body never landed")


class FlyingBodyTest(unittest.TestCase):
    def test_a_body_starts_on_the_ground(self) -> None:
        ball = _ball()
        self.assertEqual((ball.z, ball.vz), (0.0, 0.0))
        self.assertFalse(ball.is_airborne)

    def test_negative_or_not_finite_heights_and_speeds_are_rejected(self) -> None:
        for z in (-1.0, math.inf, math.nan):
            with self.subTest(z=z), self.assertRaises(ValueError):
                _ball(z=z)
        for vz in (math.inf, math.nan):
            with self.subTest(vz=vz), self.assertRaises(ValueError):
                _ball(vz=vz)

    def test_a_body_on_the_ground_cannot_move_down(self) -> None:
        with self.assertRaises(ValueError):
            _ball(vz=-1.0)

    def test_a_static_body_cannot_leave_the_ground(self) -> None:
        for z, vz in ((1.0, 0.0), (0.0, 1.0)):
            with self.subTest(z=z, vz=vz), self.assertRaises(ValueError):
                Body(Circle(RADIUS), 0.0, 0.0, is_static=True, z=z, vz=vz)

    def test_airborne_means_above_the_ground_or_leaving_it(self) -> None:
        self.assertTrue(_ball(z=1.0).is_airborne)
        self.assertTrue(_ball(vz=1.0).is_airborne)
        self.assertFalse(_ball(vx=1.0).is_airborne)


class GravityTest(unittest.TestCase):
    def test_gravity_must_be_positive_and_finite(self) -> None:
        for gravity in (0.0, -1.0, math.inf, math.nan):
            with self.subTest(gravity=gravity), self.assertRaises(ValueError):
                PhysicsWorld(gravity)

    def test_the_world_uses_the_gravity_it_was_given(self) -> None:
        ball = _ball(vx=1.0, vz=1.0)  # with g = 2, one second in the air: it lands as the 2nd step ends
        world = PhysicsWorld(2.0)
        world.add(ball)
        self.assertEqual(world.landing(ball), (1.0, 0.0))
        self.assertEqual(_fly(world, ball, 0.5), 2)
        self.assertAlmostEqual(ball.x, 1.0, places=PLACES)

    def test_the_height_follows_the_parabola_at_every_step(self) -> None:
        ball = _ball(vz=LAUNCH_SPEED)
        world = _world(ball)
        steps_in_the_air = math.floor(2 * LAUNCH_SPEED / GRAVITY / STEP)
        for step in range(1, steps_in_the_air + 1):
            world.step(STEP)
            t = step * STEP
            with self.subTest(step=step):
                self.assertAlmostEqual(ball.z, LAUNCH_SPEED * t - GRAVITY * t * t / 2, places=PLACES)
                self.assertAlmostEqual(ball.vz, LAUNCH_SPEED - GRAVITY * t, places=PLACES)

    def test_the_top_of_the_arc_is_v_squared_over_2g(self) -> None:
        ball = _ball(vz=LAUNCH_SPEED)
        world = _world(ball)
        top = 0.0
        while ball not in world.landings:
            world.step(STEP)
            top = max(top, ball.z)
        apex = LAUNCH_SPEED * LAUNCH_SPEED / (2 * GRAVITY)
        self.assertLessEqual(top, apex)
        self.assertGreaterEqual(top, apex - GRAVITY * STEP * STEP / 8)  # the apex is at most half a step away

    def test_the_flight_takes_2v_over_g(self) -> None:
        ball = _ball(vz=LAUNCH_SPEED)
        self.assertEqual(_fly(_world(ball), ball), math.ceil(2 * LAUNCH_SPEED / GRAVITY / STEP))


class LandingTest(unittest.TestCase):
    def test_a_launched_ball_lands_where_its_shadow_said(self) -> None:
        launches = {
            "thrown up and sideways": (0.0, LAUNCH_SPEED, 120.0, -80.0, STEP),
            "dropped while moving": (40.0, 0.0, 300.0, 0.0, STEP),
            "thrown down": (10.0, -50.0, -200.0, 60.0, STEP),
            "longer steps": (0.0, 300.0, 90.0, 90.0, 1 / 30),
            "lands in its first step": (5.0, 20.0, 50.0, 0.0, 0.5),
        }
        for name, (z, vz, vx, vy, dt) in launches.items():
            with self.subTest(name):
                ball = _ball(3.0, 4.0, vx, vy, z=z, vz=vz)
                world = _world(ball)
                x, y = world.landing(ball)
                _fly(world, ball, dt)
                self.assertAlmostEqual(ball.x, x, places=PLACES)
                self.assertAlmostEqual(ball.y, y, places=PLACES)
                self.assertEqual((ball.z, ball.vz), (0.0, 0.0))

    def test_a_ball_that_lands_mid_step_stops_there_for_the_rest_of_the_step(self) -> None:
        ball = _ball(vx=100.0, vz=GRAVITY / 10)  # lands after 0.2 s, at x = 20
        _world(ball).step(0.5)
        self.assertAlmostEqual(ball.x, 20.0, places=PLACES)

    def test_a_landing_is_reported_once_in_its_step(self) -> None:
        ball = _ball(vz=LAUNCH_SPEED)
        world = _world(ball)
        _fly(world, ball)
        self.assertEqual(list(world.landings), [ball])
        world.step(STEP)
        self.assertEqual(list(world.landings), [])

    def test_a_body_on_the_ground_lands_where_it_is(self) -> None:
        ball = _ball(3.0, 4.0, vx=100.0)
        self.assertEqual(_world(ball).landing(ball), (3.0, 4.0))

    def test_time_to_land_is_the_root_of_the_parabola(self) -> None:
        for z, vz in ((0.0, LAUNCH_SPEED), (40.0, 0.0), (10.0, -50.0), (0.0, 0.0)):
            with self.subTest(z=z, vz=vz):
                t = time_to_land(z, vz, GRAVITY)
                self.assertGreaterEqual(t, 0.0)
                self.assertAlmostEqual(z + vz * t - GRAVITY * t * t / 2, 0.0, places=PLACES)
        self.assertAlmostEqual(time_to_land(0.0, LAUNCH_SPEED, GRAVITY), 2 * LAUNCH_SPEED / GRAVITY)


class AirTest(unittest.TestCase):
    def test_no_friction_in_the_air_and_friction_again_after_landing(self) -> None:
        ball = _ball(vx=200.0, vz=LAUNCH_SPEED, friction=FRICTION)
        world = _world(ball)
        while ball not in world.landings:
            world.step(STEP)
            self.assertEqual(ball.vx, 200.0)
        world.step(STEP)
        self.assertAlmostEqual(ball.vx, 200.0 - FRICTION * STEP)

    def test_a_ball_on_the_ground_never_leaves_it(self) -> None:
        ball = _ball(vx=100.0, friction=FRICTION)
        world = _world(ball)
        for _ in range(120):
            world.step(STEP)
            self.assertEqual((ball.z, ball.vz), (0.0, 0.0))
            self.assertEqual(list(world.landings), [])

    def test_a_ball_in_the_air_flies_over_another_ball(self) -> None:
        for flying_first in (False, True):
            with self.subTest(flying_first=flying_first):
                resting = _ball(5.0)
                flying = _ball(vx=SIDE_SPEED, vz=LAUNCH_SPEED)  # over the resting ball from the 4th to the 6th step
                world = _world(flying, resting) if flying_first else _world(resting, flying)
                for _ in range(10):
                    self.assertEqual(list(world.step(STEP)), [])
                self.assertEqual((resting.x, resting.vx), (5.0, 0.0))

    def test_a_fast_ball_on_the_ground_passes_under_a_ball_in_the_air(self) -> None:
        bullet = _ball(vx=BULLET_SPEED)
        _world(bullet, _ball(50.0, z=HIGH)).step(STEP)
        self.assertAlmostEqual(bullet.x, BULLET_SPEED * STEP)

    def test_a_ball_that_lands_on_another_pushes_it(self) -> None:
        resting = _ball()
        falling = _ball(0.5, z=10.0)
        world = _world(resting, falling)
        contacts: list[Contact] = []
        while falling not in world.landings:
            contacts = list(world.step(STEP))
        self.assertEqual(len(contacts), 1)
        self.assertGreaterEqual(math.dist((resting.x, resting.y), (falling.x, falling.y)), TOUCHING - ROUNDING)


if __name__ == "__main__":
    unittest.main()
