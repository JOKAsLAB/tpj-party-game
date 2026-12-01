import json
import math
import unittest
from typing import Any

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.minigames.petanque.simulation import (
    BALL_RADIUS,
    CHARGE_SECONDS,
    CIRCLE_X,
    CIRCLE_Y,
    JACK_SPOTS,
    PetanqueSimulation,
    stop_distance,
)
from party.minigames.petanque.state import PetanqueState, Phase
from party.minigames.petanque.stones import STONES, STONES_FILE, Stone, load_stones
from party.physics.body import Polygon

DT: float = 1 / TICK_RATE
AWAY: tuple[tuple[float, float], ...] = ((100.0, 100.0),)  # the jack far from the straight line, out of the way
CHARGE_TICKS: int = 32  # lands 229 ahead, just short of STONE_AHEAD, and would roll on to where it stands
STONE_AHEAD: Stone = Stone(CIRCLE_X, CIRCLE_Y - 260.0, Polygon(((-30.0, 10.0), (0.0, -25.0), (30.0, 10.0))))
STONE_NEAR_EDGE: float = STONE_AHEAD.y + 10.0  # the edge of STONE_AHEAD that faces the circle
SETTLE_TICKS: int = 10 * TICK_RATE


def _data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(STONES_FILE.read_text(encoding="utf-8"))
    return data


def _throw_straight(stones: tuple[Stone, ...]) -> PetanqueState:
    """Seat 0 throws straight ahead with CHARGE_TICKS of charge, and everything settles."""
    simulation = PetanqueSimulation(AWAY, stones)
    state = simulation.initial_state()
    tick = 0
    neutral = PlayerIntent()
    for intent in [PlayerIntent(charging=True)] * CHARGE_TICKS + [PlayerIntent(released=True)]:
        tick += 1
        state = simulation.update(tick, (intent, neutral), DT)
    for _ in range(SETTLE_TICKS):
        if state.phase is not Phase.MOVING:
            return state
        tick += 1
        state = simulation.update(tick, (neutral, neutral), DT)
    raise AssertionError("the ball never stopped")


class LoadStonesTest(unittest.TestCase):
    def test_the_field_has_its_irregular_convex_stones(self) -> None:
        self.assertGreaterEqual(len(STONES), 3)
        for stone in STONES:
            with self.subTest(stone=stone):
                self.assertIsInstance(stone.polygon, Polygon)  # convex, or Polygon would refuse it
                sides = [math.dist(a, b) for a, b in zip(stone.polygon.points, stone.polygon.points[1:])]
                self.assertGreater(max(sides) - min(sides), 1.0)  # irregular: sides of different lengths

    def test_a_mistake_in_the_file_is_found_while_loading(self) -> None:
        def missing(data: dict[str, Any]) -> None:
            del data["stones"][0]["points"]

        def concave(data: dict[str, Any]) -> None:
            data["stones"][0]["points"] = [[0, 0], [40, 0], [10, 10], [0, 40]]

        def two_points(data: dict[str, Any]) -> None:
            data["stones"][0]["points"] = [[0, 0], [40, 0]]

        for name, breaks in (("missing", missing), ("concave", concave), ("two points", two_points)):
            data = _data()
            breaks(data)
            with self.subTest(name), self.assertRaises(ValueError):
                load_stones(json.dumps(data))


class StonesOnTheFieldTest(unittest.TestCase):
    def test_the_games_stones_keep_clear_of_the_circle_and_the_jacks_spots(self) -> None:
        PetanqueSimulation(JACK_SPOTS, STONES)  # refuses stones in the way

    def test_a_stone_on_the_circle_or_on_a_jacks_spot_is_refused(self) -> None:
        on_circle = Stone(CIRCLE_X, CIRCLE_Y, STONE_AHEAD.polygon)
        on_spot = Stone(JACK_SPOTS[0][0], JACK_SPOTS[0][1], STONE_AHEAD.polygon)
        off_field = Stone(-10.0, 300.0, STONE_AHEAD.polygon)
        for stone in (on_circle, on_spot, off_field):
            with self.subTest(stone=stone), self.assertRaises(ValueError):
                PetanqueSimulation(JACK_SPOTS, (stone,))

    def test_a_rolling_ball_stops_against_a_stone_instead_of_rolling_through(self) -> None:
        self.assertGreater(stop_distance(CHARGE_TICKS * DT / CHARGE_SECONDS) + BALL_RADIUS, CIRCLE_Y - STONE_NEAR_EDGE)
        free = _throw_straight(())
        (ball,) = free.balls
        self.assertLess(ball.y - BALL_RADIUS, STONE_NEAR_EDGE)  # with no stone, it ends where the stone stands
        blocked = _throw_straight((STONE_AHEAD,))
        (ball,) = blocked.balls
        self.assertGreater(ball.y, free.balls[0].y)  # the stone stopped it short
        self.assertGreaterEqual(ball.y - BALL_RADIUS, STONE_NEAR_EDGE - 0.5)  # outside the stone, give or take the skin
