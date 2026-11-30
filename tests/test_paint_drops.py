import math
import unittest

from party.core.loop import TICK_RATE
from party.minigames.paint.drops import Drops, fly, land
from party.physics.world import GRAVITY, time_to_land

DT: float = 1 / TICK_RATE
UP: float = 160.0  # world units per second upwards
FLIGHT_SECONDS: float = time_to_land(0.0, UP, GRAVITY)
FLIGHT_TICKS: int = math.ceil(FLIGHT_SECONDS * TICK_RATE)  # the tick a drop added before tick 1 lands in


class _Landings:
    """A paint that writes down every landing instead of painting."""

    def __init__(self) -> None:
        self.seen: list[tuple[float, float, int]] = []

    def __call__(self, x: float, y: float, seat: int) -> None:
        self.seen.append((x, y, seat))


def _tick(drops: Drops, paint: _Landings) -> int:
    fly(drops, GRAVITY, DT)
    return land(drops, paint)


class DropsTest(unittest.TestCase):
    def test_a_new_drop_is_on_the_floor_going_up(self) -> None:
        drops = Drops(4)
        self.assertTrue(drops.add(1, 10.0, 20.0, 3.0, 4.0, UP))
        self.assertEqual(drops.count, 1)
        self.assertEqual(
            (drops.seat[0], drops.x[0], drops.y[0], drops.z[0], drops.vx[0], drops.vy[0], drops.vz[0]),
            (1, 10.0, 20.0, 0.0, 3.0, 4.0, UP),
        )

    def test_a_full_store_adds_nothing(self) -> None:
        drops = Drops(2)
        self.assertTrue(drops.add(0, 0.0, 0.0, 0.0, 0.0, UP))
        self.assertTrue(drops.add(0, 0.0, 0.0, 0.0, 0.0, UP))
        self.assertFalse(drops.add(1, 5.0, 5.0, 0.0, 0.0, UP))
        self.assertEqual(drops.count, 2)
        self.assertEqual(drops.capacity, 2)

    def test_a_drop_must_leave_upwards(self) -> None:
        for vz in (0.0, -1.0):
            with self.subTest(vz=vz), self.assertRaises(ValueError):
                Drops(1).add(0, 0.0, 0.0, 0.0, 0.0, vz)

    def test_room_for_one_drop_at_least(self) -> None:
        with self.assertRaises(ValueError):
            Drops(0)

    def test_a_removed_drop_takes_the_last_ones_place(self) -> None:
        drops = Drops(3)
        for seat, x in ((0, 1.0), (1, 2.0), (0, 3.0)):
            drops.add(seat, x, 0.0, x, 0.0, UP)
        drops.remove(0)
        self.assertEqual(drops.count, 2)
        self.assertEqual([drops.x[i] for i in range(drops.count)], [3.0, 2.0])
        self.assertEqual([drops.vx[i] for i in range(drops.count)], [3.0, 2.0])  # every component moved
        self.assertEqual([drops.seat[i] for i in range(drops.count)], [0, 1])


class FlyAndLandTest(unittest.TestCase):
    def test_a_drop_flies_an_arc_and_lands_where_its_speed_takes_it(self) -> None:
        drops, paint = Drops(1), _Landings()
        drops.add(1, 100.0, 200.0, 60.0, -30.0, UP)
        highest = 0.0
        for _ in range(FLIGHT_TICKS - 1):
            self.assertEqual(_tick(drops, paint), 0)
            highest = max(highest, drops.z[0])
        self.assertAlmostEqual(highest, UP * UP / (2 * GRAVITY), delta=UP * DT)  # the top of the parabola
        self.assertEqual(_tick(drops, paint), 1)
        self.assertEqual(drops.count, 0)
        ((x, y, seat),) = paint.seen
        self.assertAlmostEqual(x, 100.0 + 60.0 * FLIGHT_SECONDS)
        self.assertAlmostEqual(y, 200.0 - 30.0 * FLIGHT_SECONDS)
        self.assertEqual(seat, 1)

    def test_drops_that_land_together_all_paint_and_the_others_stay(self) -> None:
        drops, paint = Drops(4), _Landings()
        drops.add(0, 0.0, 0.0, 1.0, 0.0, UP)
        drops.add(1, 10.0, 0.0, 0.0, 0.0, UP * 2)  # flies longer
        drops.add(1, 20.0, 0.0, 2.0, 0.0, UP)
        drops.add(0, 30.0, 0.0, 3.0, 0.0, UP * 2)
        for _ in range(FLIGHT_TICKS):
            _tick(drops, paint)
        self.assertEqual(sorted(seat for _, _, seat in paint.seen), [0, 1])
        self.assertEqual(sorted(round(x) for x, _, _ in paint.seen), [0, 21])
        self.assertEqual(drops.count, 2)
        still = sorted(drops.x[i] for i in range(drops.count))
        self.assertEqual(still[0], 10.0)
        self.assertAlmostEqual(still[1], 30.0 + 3.0 * FLIGHT_TICKS * DT)

    def test_no_drop_no_work(self) -> None:
        drops, paint = Drops(1), _Landings()
        self.assertEqual(_tick(drops, paint), 0)
        self.assertEqual(paint.seen, [])
