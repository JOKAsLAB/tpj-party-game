"""Hockey obstacles as data: what kinds there are and where they stand come from a JSON file."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from party.minigames.hockey.data import Colour, colour, field
from party.physics.body import MAX_RESTITUTION, MIN_RESTITUTION, Compound, Point, Polygon
from party.physics.concave import convex_parts, make_compound

OBSTACLES_FILE: Path = Path(__file__).with_name("obstacles.json")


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
    kinds = {name: _kind(name, fields) for name, fields in field(data, "types").items()}
    obstacles: list[Obstacle] = []
    for placed in field(data, "arena"):
        name = field(placed, "type")
        if name not in kinds:
            raise ValueError(f"unknown obstacle type {name!r}")
        x, y, angle = (float(field(placed, key)) for key in ("x", "y", "angle"))
        obstacles.append(Obstacle(kinds[name], x, y, angle))
    return tuple(obstacles)


def _kind(name: str, fields: dict[str, Any]) -> ObstacleType:
    """One kind: a convex outline is a Polygon, a concave one a Compound of hull and parts."""
    outline = tuple((float(x), float(y)) for x, y in field(fields, "outline"))
    parts = convex_parts(outline)
    shape: Polygon | Compound = Polygon(parts[0]) if len(parts) == 1 else make_compound(outline)
    restitution = float(field(fields, "restitution"))
    if not MIN_RESTITUTION <= restitution <= MAX_RESTITUTION:
        raise ValueError(
            f"{name}: restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {restitution}"
        )
    return ObstacleType(name, outline, shape, restitution, colour(name, field(fields, "colour")))


ARENA_OBSTACLES: tuple[Obstacle, ...] = load_obstacles(OBSTACLES_FILE.read_text(encoding="utf-8"))
