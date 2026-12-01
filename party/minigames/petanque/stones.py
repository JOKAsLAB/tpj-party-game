"""The petanque's stones as data: where they lie and their outlines come from a JSON file."""

import json
from dataclasses import dataclass
from pathlib import Path

from party.core.data import field
from party.physics.body import Polygon

STONES_FILE: Path = Path(__file__).with_name("stones.json")
STONE_RESTITUTION: float = 0.4  # a stone gives back less than a ball: it does not ring, it thuds


@dataclass(frozen=True, slots=True)
class Stone:
    """A stone on the field: a convex polygon, in its own coordinates, and where its centre lies.
    The physics tests a ball against it with GJK (P6 p.16; ADR 0049)."""

    x: float
    y: float
    polygon: Polygon


def load_stones(text: str) -> tuple[Stone, ...]:
    """Read the stones from JSON text. A missing field, fewer than three points or an outline that
    is not convex (Polygon refuses it: GJK works only on convex shapes) raises ValueError while
    loading, not a strange hit in the middle of a match."""
    stones: list[Stone] = []
    for fields in field(json.loads(text), "stones"):
        points = tuple((float(x), float(y)) for x, y in field(fields, "points"))
        stones.append(Stone(float(field(fields, "x")), float(field(fields, "y")), Polygon(points)))
    return tuple(stones)


STONES: tuple[Stone, ...] = load_stones(STONES_FILE.read_text(encoding="utf-8"))
