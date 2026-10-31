"""The physics world: owns the bodies and moves them one step at a time."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body


@dataclass(frozen=True, slots=True)
class Contact:
    """Two bodies touching. The normal is a unit vector from `a` to `b`; `depth` is the overlap."""

    a: Body
    b: Body
    normal_x: float
    normal_y: float
    depth: float


class PhysicsWorld:
    """The game loop calls `step` with a fixed dt (Game Loop, P4), so the result does not
    depend on the frame rate."""

    __slots__ = ("_bodies", "_contacts")

    def __init__(self) -> None:
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies

    def add(self, body: Body) -> None:
        if body in self._bodies:
            raise ValueError("body is already in the world")
        self._bodies.append(body)

    def remove(self, body: Body) -> None:
        if body not in self._bodies:
            raise ValueError("body is not in the world")
        self._bodies.remove(body)

    def step(self, dt: float) -> Sequence[Contact]:
        """Advance every moving body by its velocity. Returns this step's contacts in a list that
        is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        for body in self._bodies:
            if not body.is_static:
                body.x += body.vx * dt
                body.y += body.vy * dt
        self._contacts.clear()
        return self._contacts
