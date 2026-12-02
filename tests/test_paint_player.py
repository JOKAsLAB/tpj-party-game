import math
import unittest

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.minigames.paint.player import (
    AIM_SPEED,
    CHARGE_SECONDS,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    SHOT_COOLDOWN,
    Aim,
    Launcher,
    Movement,
    Painter,
)
from party.minigames.paint.shots import SHOTS
from party.physics.body import Body, Circle

DT: float = 1 / TICK_RATE
WIDTH: float = 800.0
HEIGHT: float = 600.0
COOLDOWN_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)
USUAL, FAST, WIDE = SHOTS.prototypes
SECONDS: float = 1.0  # how long a picked-up shot lasts in these tests


def _body(x: float = 400.0, y: float = 300.0) -> Body:
    return Body(Circle(PLAYER_RADIUS), x, y)


class MovementTest(unittest.TestCase):
    def test_the_stick_sets_the_bodys_velocity(self) -> None:
        body = _body()
        Movement(body, WIDTH, HEIGHT).update(PlayerIntent(move_x=1.0), DT)
        self.assertEqual((body.vx, body.vy), (PLAYER_SPEED, 0.0))

    def test_a_diagonal_is_no_faster(self) -> None:
        body = _body()
        Movement(body, WIDTH, HEIGHT).update(PlayerIntent(move_x=1.0, move_y=1.0), DT)
        self.assertAlmostEqual(math.hypot(body.vx, body.vy), PLAYER_SPEED)

    def test_the_step_ends_at_the_edge_at_most(self) -> None:
        body = _body(x=PLAYER_RADIUS + 1.0)
        Movement(body, WIDTH, HEIGHT).update(PlayerIntent(move_x=-1.0), DT)
        self.assertAlmostEqual(body.x + body.vx * DT, PLAYER_RADIUS)

    def test_the_step_ends_at_the_right_and_bottom_edges_at_most(self) -> None:
        body = _body(x=WIDTH - PLAYER_RADIUS - 1.0, y=HEIGHT - PLAYER_RADIUS - 1.0)
        Movement(body, WIDTH, HEIGHT).update(PlayerIntent(move_x=1.0, move_y=1.0), DT)
        self.assertAlmostEqual(body.x + body.vx * DT, WIDTH - PLAYER_RADIUS)
        self.assertAlmostEqual(body.y + body.vy * DT, HEIGHT - PLAYER_RADIUS)

    def test_confine_brings_a_pushed_body_back_and_stops_it(self) -> None:
        body = _body(x=WIDTH + 5.0)
        body.vx = 50.0
        Movement(body, WIDTH, HEIGHT).confine()
        self.assertEqual((body.x, body.vx), (WIDTH - PLAYER_RADIUS, 0.0))


class AimTest(unittest.TestCase):
    def test_turning_turns_the_angle(self) -> None:
        aim = Aim(0.0)
        aim.update(PlayerIntent(turn=1.0), DT)
        self.assertAlmostEqual(aim.angle, AIM_SPEED * DT)

    def test_the_angle_stays_within_half_a_turn_each_way(self) -> None:
        aim = Aim(math.pi - 0.01)
        for _ in range(TICK_RATE):
            aim.update(PlayerIntent(turn=1.0), DT)
        self.assertLessEqual(abs(aim.angle), math.pi)


class LauncherTest(unittest.TestCase):
    def test_a_tap_shoots_with_no_charge(self) -> None:
        self.assertEqual(Launcher(USUAL).update(PlayerIntent(released=True), DT), 0.0)

    def test_holding_charges_up_to_full_and_the_shot_spends_it(self) -> None:
        launcher = Launcher(USUAL)
        for _ in range(2 * TICK_RATE):
            self.assertIsNone(launcher.update(PlayerIntent(charging=True), DT))
        self.assertEqual(launcher.charge, 1.0)  # stops at full
        self.assertEqual(launcher.update(PlayerIntent(released=True), DT), 1.0)
        self.assertEqual(launcher.charge, 0.0)

    def test_a_charge_let_go_of_without_a_shot_is_lost(self) -> None:
        launcher = Launcher(USUAL)
        for _ in range(TICK_RATE // 2):
            launcher.update(PlayerIntent(charging=True), DT)
        launcher.update(PlayerIntent(), DT)  # a pause or a lost focus sends the neutral intent
        self.assertEqual(launcher.charge, 0.0)
        self.assertEqual(launcher.update(PlayerIntent(released=True), DT), 0.0)  # the tap that follows

    def test_a_release_during_the_cooldown_is_lost(self) -> None:
        launcher = Launcher(USUAL)
        launcher.update(PlayerIntent(released=True), DT)
        self.assertIsNone(launcher.update(PlayerIntent(released=True), DT))
        for _ in range(COOLDOWN_TICKS):
            launcher.update(PlayerIntent(), DT)
        self.assertEqual(launcher.update(PlayerIntent(released=True), DT), 0.0)


class PainterTest(unittest.TestCase):
    def test_one_intent_reaches_every_component(self) -> None:
        painter = Painter(400.0, 300.0, 0.0, WIDTH, HEIGHT, USUAL)
        charge = painter.update(PlayerIntent(move_y=1.0, turn=-1.0, released=True), DT)
        self.assertEqual(charge, 0.0)
        self.assertEqual(painter.body.vy, PLAYER_SPEED)
        self.assertAlmostEqual(painter.aim.angle, -AIM_SPEED * DT)

    def test_the_snapshot_reads_the_components(self) -> None:
        painter = Painter(100.0, 200.0, 0.5, WIDTH, HEIGHT, USUAL)
        painter.update(PlayerIntent(charging=True), DT)
        player = painter.snapshot()
        self.assertEqual((player.x, player.y, player.aim), (100.0, 200.0, 0.5))
        self.assertAlmostEqual(player.charge, DT / CHARGE_SECONDS)

    def test_components_are_separate_objects_of_each_player(self) -> None:
        first = Painter(100.0, 200.0, 0.0, WIDTH, HEIGHT, USUAL)
        second = Painter(700.0, 200.0, math.pi, WIDTH, HEIGHT, USUAL)
        first.update(PlayerIntent(charging=True), DT)
        self.assertEqual(second.launcher.charge, 0.0)
        self.assertIsNot(first.movement, second.movement)

    def test_the_body_stays_inside_the_width_and_the_height(self) -> None:
        """Past the far corner, so that a width and a height swapped stop the body short on one side."""
        painter = Painter(WIDTH + 5.0, HEIGHT + 5.0, 0.0, WIDTH, HEIGHT, USUAL)
        painter.confine()
        self.assertEqual((painter.body.x, painter.body.y), (WIDTH - PLAYER_RADIUS, HEIGHT - PLAYER_RADIUS))


class LauncherShotTest(unittest.TestCase):
    def test_it_shoots_clones_of_the_usual_shot_at_first(self) -> None:
        launcher = Launcher(USUAL)
        ball = launcher.shoot(1)
        self.assertIsNot(ball, USUAL)
        self.assertEqual((ball.kind, ball.seat), (USUAL.kind, 1))

    def test_a_loaded_shot_lasts_its_time_then_the_usual_one_comes_back(self) -> None:
        launcher = Launcher(USUAL)
        launcher.load(WIDE, SECONDS)
        self.assertEqual(launcher.shoot(0).kind, WIDE.kind)
        for _ in range(TICK_RATE - 1):
            launcher.update(PlayerIntent(), DT)
        self.assertIs(launcher.prototype, WIDE)
        launcher.update(PlayerIntent(), DT)
        launcher.update(PlayerIntent(), DT)
        self.assertIs(launcher.prototype, USUAL)

    def test_the_snapshot_says_the_kind_held(self) -> None:
        painter = Painter(100.0, 200.0, 0.0, WIDTH, HEIGHT, USUAL)
        painter.launcher.load(FAST, SECONDS)
        self.assertEqual(painter.snapshot().shot, FAST.kind)
