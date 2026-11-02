"""Hockey obstacles as data: what kinds there are and where they stand come from a JSON file."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from party.physics.body import MAX_RESTITUTION, MIN_RESTITUTION, Compound, Point, Polygon
from party.physics.concave import convex_parts, make_compound

OBSTACLES_FILE: Path = Path(__file__).with_name("obstacles.json")
COLOUR_CHANNELS: int = 3  # red, green, blue
COLOUR_MAX: int = 255

Colour = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class ObstacleType:
    """Type Object (P4 pp.30-31): one kind of obstacle, with what every obstacle of that kind
    shares: its outline, the shape the physics tests, how bouncy it is and its colour. Adding a
    kind is a few lines of JSON, not a new class."""

    name: str
    outline: tuple[Point, ...]
    shape: Polygon | Compound
    restitution: float
    colour: Colour


@dataclass(frozen=True, slots=True)
class Obstacle:
    """The typed object of Type Object (P4 pp.30-31): one obstacle in the arena. It points to its
    kind for everything shared and keeps only where it stands."""

    kind: ObstacleType
    x: float
    y: float
    angle: float


def load_obstacles(text: str) -> tuple[Obstacle, ...]:
    """Read the kinds and the arena from JSON text. A mistake in the file (an unknown kind, a
    missing field, a colour out of range, an outline that crosses itself) raises ValueError while
    loading, not a strange hit in the middle of a match."""
    data = json.loads(text)
    kinds = {name: _kind(name, fields) for name, fields in _field(data, "types").items()}
    obstacles: list[Obstacle] = []
    for placed in _field(data, "arena"):
        name = _field(placed, "type")
        if name not in kinds:
            raise ValueError(f"unknown obstacle type {name!r}")
        x, y, angle = (float(_field(placed, key)) for key in ("x", "y", "angle"))
        obstacles.append(Obstacle(kinds[name], x, y, angle))
    return tuple(obstacles)


def _kind(name: str, fields: dict[str, Any]) -> ObstacleType:
    """One kind: a convex outline is a Polygon, a concave one a Compound of hull and parts."""
    outline = tuple((float(x), float(y)) for x, y in _field(fields, "outline"))
    parts = convex_parts(outline)
    shape: Polygon | Compound = Polygon(parts[0]) if len(parts) == 1 else make_compound(outline)
    restitution = float(_field(fields, "restitution"))
    if not MIN_RESTITUTION <= restitution <= MAX_RESTITUTION:
        raise ValueError(
            f"{name}: restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {restitution}"
        )
    colour = tuple(int(channel) for channel in _field(fields, "colour"))
    if len(colour) != COLOUR_CHANNELS or not all(0 <= channel <= COLOUR_MAX for channel in colour):
        raise ValueError(
            f"{name}: colour must be {COLOUR_CHANNELS} numbers in [0, {COLOUR_MAX}], got {colour}"
        )
    return ObstacleType(name, outline, shape, restitution, (colour[0], colour[1], colour[2]))


def _field(fields: dict[str, Any], key: str) -> Any:
    if key not in fields:
        raise ValueError(f"missing field {key!r}")
    return fields[key]


ARENA_OBSTACLES: tuple[Obstacle, ...] = load_obstacles(OBSTACLES_FILE.read_text(encoding="utf-8"))
