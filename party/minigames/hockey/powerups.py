"""Hockey power-ups as data: their kinds, each with its effect as a bytecode program, and where
and how often they appear. All of it comes from a JSON file."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from party.minigames.hockey.bytecode import assemble
from party.minigames.hockey.data import Colour, colour, field
from party.minigames.hockey.state import POWERUP_KIND_MAX
from party.physics.body import Point

POWERUPS_FILE: Path = Path(__file__).with_name("powerups.json")


@dataclass(frozen=True, slots=True)
class PowerUpType:
    """Type Object (P4 pp.30-31): one kind of power-up, with its colour and its effect, a small
    program run by the stack VM (Bytecode, P4 p.27). The power-up on the ice points to its kind
    by number, which travels in one byte of the state."""

    name: str
    colour: Colour
    code: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class PowerUpSchedule:
    """The kinds, in the file's order, and when and where they appear: one at a time, every
    `every_seconds` after the last was taken, at the spots in turn."""

    kinds: tuple[PowerUpType, ...]
    spots: tuple[Point, ...]
    every_seconds: float


def load_powerups(text: str) -> PowerUpSchedule:
    """Read the schedule from JSON text. Each program is assembled and checked now, so a mistake
    in the file (a program that would break the stack, a bad colour, no spots, no kinds, a
    period that is not positive) raises ValueError while loading."""
    data = json.loads(text)
    kinds = tuple(
        PowerUpType(name, colour(name, field(fields, "colour")), assemble(field(fields, "program")))
        for name, fields in field(data, "types").items()
    )
    if not 0 < len(kinds) <= POWERUP_KIND_MAX:
        raise ValueError(f"there must be 1 to {POWERUP_KIND_MAX} power-up types, got {len(kinds)}")
    spots = tuple((float(x), float(y)) for x, y in field(data, "spots"))
    if not spots:
        raise ValueError("power-ups need at least one spot")
    every_seconds = float(field(data, "every_seconds"))
    if not (math.isfinite(every_seconds) and every_seconds > 0):
        raise ValueError(f"every_seconds must be positive and finite, got {every_seconds}")
    return PowerUpSchedule(kinds, spots, every_seconds)


POWERUPS: PowerUpSchedule = load_powerups(POWERUPS_FILE.read_text(encoding="utf-8"))
