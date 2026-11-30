"""The Pinta's kinds of shot, as prototypes to clone, and when and where the floor offers them. All of
it comes from a JSON file."""

import copy
import json
import math
from dataclasses import dataclass
from pathlib import Path

from party.core.data import Colour, colour, field
from party.physics.world import GRAVITY, time_to_land

SHOTS_FILE: Path = Path(__file__).with_name("shots.json")
NO_SEAT: int = -1  # the seat of a prototype: it is nobody's ball until it is cloned
MIN_KINDS: int = 2  # the usual shot, and one at least to pick up
MAX_KINDS: int = 255  # a kind travels in one byte, and 255 means "no pick-up" in the state

Direction = tuple[float, float]  # cos and sin of a direction along the floor


@dataclass(slots=True)
class Shot:
    """Prototype (P4 pp.15-17): one kind of shot, made once from the file with everything worked
    out (how long it flies, the directions of its drops), and copied for every ball that leaves a
    player. `clone` is the copy: a new Shot with this one's values and the seat of the ball, without
    working anything out again. The ball keeps its clone, which says how it splashes when it lands."""

    kind: int  # its place in the file, which the state carries
    name: str
    colour: Colour  # of its pick-up on the floor and of the ring round the player who holds it
    launch_speed: float  # world units per second upwards: it sets how long the ball flies
    flight_seconds: float
    ball_radius: float
    splat_radius: float  # world units round the landing point that the paint covers
    directions: tuple[Direction, ...]  # one for each drop of the splash, evenly round it
    seat: int = NO_SEAT

    def clone(self, seat: int) -> "Shot":
        """A copy of this shot for a ball of `seat`. The copy is shallow: the directions are the
        same tuple, which nobody changes."""
        shot = copy.copy(self)
        shot.seat = seat
        return shot


@dataclass(frozen=True, slots=True)
class ShotSchedule:
    """The prototypes, in the file's order, the first being the shot every player starts with; and
    the pick-ups: one at a time, every `every_seconds` after the last was taken, at the spots in
    turn, of each kind but the first in turn. Taking one gives its shot for `lasts_seconds`."""

    prototypes: tuple[Shot, ...]
    spots: tuple[tuple[float, float], ...]
    every_seconds: float
    lasts_seconds: float

    def check_spots(self, width: float, height: float) -> None:
        """Raise ValueError if a spot is off an arena `width` by `height`: no player could take a
        pick-up there, and the state cannot carry a negative one. The file does not know the arena,
        so the simulation, which does, calls this while it loads."""
        for x, y in self.spots:
            if not (0.0 <= x <= width and 0.0 <= y <= height):
                raise ValueError(f"pick-up spot ({x}, {y}) is off the {width} by {height} arena")


def _positive(name: str, value: float) -> float:
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be positive and finite, got {value}")
    return value


def _directions(drops: int) -> tuple[Direction, ...]:
    """`drops` directions along the floor, one every full turn / `drops`."""
    return tuple((math.cos(math.tau * k / drops), math.sin(math.tau * k / drops)) for k in range(drops))


def load_shots(text: str) -> ShotSchedule:
    """Read the prototypes and the pick-ups from JSON text. A mistake in the file (a missing field,
    a speed or a radius that is not positive, fewer than two kinds, no spots) raises ValueError
    while loading."""
    data = json.loads(text)
    prototypes: list[Shot] = []
    for kind, (name, fields) in enumerate(field(data, "types").items()):
        launch_speed = _positive(f"{name}: launch_speed", float(field(fields, "launch_speed")))
        drops = int(field(fields, "drops"))
        if drops < 0:
            raise ValueError(f"{name}: drops must not be negative, got {drops}")
        prototypes.append(Shot(
            kind, name, colour(name, field(fields, "colour")), launch_speed, time_to_land(0.0, launch_speed, GRAVITY),
            _positive(f"{name}: ball_radius", float(field(fields, "ball_radius"))),
            _positive(f"{name}: splat_radius", float(field(fields, "splat_radius"))),
            _directions(drops),
        ))
    if not MIN_KINDS <= len(prototypes) <= MAX_KINDS:
        raise ValueError(
            f"there must be {MIN_KINDS} to {MAX_KINDS} kinds of shot, the first the usual one, got {len(prototypes)}"
        )
    spots = tuple((float(x), float(y)) for x, y in field(data, "spots"))
    if not spots:
        raise ValueError("pick-ups need at least one spot")
    every_seconds = _positive("every_seconds", float(field(data, "every_seconds")))
    lasts_seconds = _positive("lasts_seconds", float(field(data, "lasts_seconds")))
    return ShotSchedule(tuple(prototypes), spots, every_seconds, lasts_seconds)


SHOTS: ShotSchedule = load_shots(SHOTS_FILE.read_text(encoding="utf-8"))
