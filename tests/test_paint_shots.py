import json
import math
import unittest
from typing import Any

from party.minigames.paint.player import SHOT_COOLDOWN
from party.minigames.paint.shots import NO_SEAT, SHOTS, SHOTS_FILE, load_shots
from party.minigames.paint.simulation import ARENA_HEIGHT, ARENA_WIDTH
from party.minigames.paint.state import MAX_BALLS_PER_SEAT
from party.physics.world import GRAVITY, time_to_land


def _data() -> dict[str, Any]:
    """The game's file, as a dictionary a test can break."""
    data: dict[str, Any] = json.loads(SHOTS_FILE.read_text(encoding="utf-8"))
    return data


class LoadShotsTest(unittest.TestCase):
    def test_the_file_gives_the_usual_shot_first_then_fast_and_wide(self) -> None:
        self.assertEqual([shot.name for shot in SHOTS.prototypes], ["normal", "fast", "wide"])
        self.assertEqual([shot.kind for shot in SHOTS.prototypes], [0, 1, 2])
        self.assertTrue(all(shot.seat == NO_SEAT for shot in SHOTS.prototypes))

    def test_what_each_kind_needs_is_worked_out_once_when_loading(self) -> None:
        for shot in SHOTS.prototypes:
            with self.subTest(shot=shot.name):
                self.assertAlmostEqual(shot.flight_seconds, time_to_land(0.0, shot.launch_speed, GRAVITY))
                self.assertTrue(all(math.isclose(math.hypot(*way), 1.0) for way in shot.directions))
        normal, fast, wide = SHOTS.prototypes
        self.assertLess(fast.flight_seconds, normal.flight_seconds)
        self.assertGreater(wide.splat_radius, normal.splat_radius)
        self.assertGreater(len(wide.directions), len(normal.directions))

    def test_every_ball_lands_before_a_seats_slots_run_out(self) -> None:
        """At most MAX_BALLS_PER_SEAT shots leave in one flight, whatever the kind."""
        for shot in SHOTS.prototypes:
            with self.subTest(shot=shot.name):
                self.assertLess(shot.flight_seconds, MAX_BALLS_PER_SEAT * SHOT_COOLDOWN)

    def test_a_mistake_in_the_file_is_found_while_loading(self) -> None:
        def missing(data: dict[str, Any]) -> None:
            del data["types"]["fast"]["splat_radius"]

        def still(data: dict[str, Any]) -> None:
            data["types"]["wide"]["launch_speed"] = 0

        def alone(data: dict[str, Any]) -> None:
            data["types"] = {"normal": data["types"]["normal"]}

        def nowhere(data: dict[str, Any]) -> None:
            data["spots"] = []

        for name, breaks in (("missing", missing), ("still", still), ("alone", alone), ("nowhere", nowhere)):
            data = _data()
            breaks(data)
            with self.subTest(name), self.assertRaises(ValueError):
                load_shots(json.dumps(data))

    def test_a_spot_off_the_arena_is_found(self) -> None:
        """No player could take a pick-up off the floor, and the state cannot carry a negative spot."""
        corners = load_shots(json.dumps(_data() | {"spots": [[0, 0], [ARENA_WIDTH, ARENA_HEIGHT]]}))
        corners.check_spots(ARENA_WIDTH, ARENA_HEIGHT)
        for spot in ([-1, 300], [400, -1], [ARENA_WIDTH + 1, 300], [400, ARENA_HEIGHT + 1]):
            schedule = load_shots(json.dumps(_data() | {"spots": [spot]}))
            with self.subTest(spot=spot), self.assertRaises(ValueError):
                schedule.check_spots(ARENA_WIDTH, ARENA_HEIGHT)


class CloneTest(unittest.TestCase):
    def test_a_clone_is_the_prototype_for_one_seat(self) -> None:
        prototype = SHOTS.prototypes[2]
        ball = prototype.clone(1)
        self.assertIsNot(ball, prototype)
        self.assertEqual(ball.seat, 1)
        self.assertEqual(
            (ball.kind, ball.launch_speed, ball.flight_seconds, ball.ball_radius, ball.splat_radius),
            (prototype.kind, prototype.launch_speed, prototype.flight_seconds, prototype.ball_radius,
             prototype.splat_radius),
        )

    def test_cloning_copies_and_does_not_work_anything_out_again(self) -> None:
        prototype = SHOTS.prototypes[0]
        self.assertIs(prototype.clone(0).directions, prototype.directions)

    def test_changing_a_clone_leaves_the_prototype_as_it_was(self) -> None:
        prototype = SHOTS.prototypes[1]
        first, second = prototype.clone(0), prototype.clone(1)
        self.assertEqual((prototype.seat, first.seat, second.seat), (NO_SEAT, 0, 1))
