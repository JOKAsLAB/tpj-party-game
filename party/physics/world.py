"""The physics world: owns the bodies and moves them one step at a time."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body, Circle
from party.physics.collision import collide, time_of_impact

CONTINUOUS_TRAVEL: float = 0.5  # radii a circle may move in a step before it is checked for tunneling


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

    __slots__ = ("_bodies", "_contacts", "_travel")

    def __init__(self) -> None:
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []
        self._travel: list[float] = []  # how long each body moves this step; reused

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
        """One step: friction changes the velocity, then the velocity moves the body (semi-implicit
        Euler), then the hits are found and resolved. A fast circle moves only up to its time of
        impact, so it cannot pass through anything. Returns this step's contacts in a list that is
        reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        bodies = self._bodies
        for body in bodies:
            if not body.is_static:
                _apply_friction(body, dt)
        travel = self._travel
        travel.clear()
        for body in bodies:
            travel.append(self._first_impact(body, dt))
        for body, time in zip(bodies, travel):
            if not body.is_static:
                body.x += body.vx * time
                body.y += body.vy * time
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts

    def _first_impact(self, body: Body, dt: float) -> float:
        """How long `body` moves this step: all of dt, or only up to its first time of impact if
        it is a circle that moves fast enough, against something, to pass through it (continuous
        collision detection, P6 pp.17-18). Slower bodies are left to the discrete test."""
        shape = body.shape
        if body.is_static or not isinstance(shape, Circle):
            return dt
        reach = shape.radius * CONTINUOUS_TRAVEL
        earliest = dt
        for other in self._bodies:
            if other is body or math.hypot(body.vx - other.vx, body.vy - other.vy) * dt <= reach:
                continue
            impact = time_of_impact(body, shape.radius, other, dt)
            if impact is not None and impact < earliest:
                earliest = impact
        return earliest

    def _find_contacts(self) -> None:
        """Test every pair once: O(n²) (P6 p.4). Hockey and petanca have about ten bodies, so no
        broad phase yet; the narrow phase (`collide`) checks each pair."""
        contacts = self._contacts
        contacts.clear()
        bodies = self._bodies
        count = len(bodies)
        for i in range(count):
            a = bodies[i]
            for j in range(i + 1, count):
                b = bodies[j]
                if a.is_static and b.is_static:
                    continue
                hit = collide(a, b)
                if hit is not None:
                    contacts.append(Contact(a, b, *hit))


def _apply_friction(body: Body, dt: float) -> None:
    """Sliding friction (ADR 0012; not in the slides): the speed drops by the same amount every
    second, whatever it is, along the velocity, and stops at zero instead of turning back."""
    if body.friction == 0.0:
        return
    speed = math.hypot(body.vx, body.vy)
    if speed == 0.0:
        return
    scale = max(speed - body.friction * dt, 0.0) / speed
    body.vx *= scale
    body.vy *= scale


def _resolve(contact: Contact) -> None:
    """Impulse resolution (P6 p.2; the impulse formula is not in the slides). Both bodies get the
    same impulse in opposite directions along the normal (third law), so the momentum is kept;
    each changes speed by impulse / mass (second law), so the lighter one changes more. Then the
    overlap is undone, shared in the same proportion."""
    a, b = contact.a, contact.b
    normal_x, normal_y = contact.normal_x, contact.normal_y
    inverse_a, inverse_b = a.inverse_mass, b.inverse_mass
    inverse_total = inverse_a + inverse_b  # never 0: two static bodies are never a contact
    closing_speed = (b.vx - a.vx) * normal_x + (b.vy - a.vy) * normal_y
    if closing_speed < 0.0:
        restitution = min(a.restitution, b.restitution)
        impulse = -(1.0 + restitution) * closing_speed / inverse_total
        a.vx -= impulse * inverse_a * normal_x
        a.vy -= impulse * inverse_a * normal_y
        b.vx += impulse * inverse_b * normal_x
        b.vy += impulse * inverse_b * normal_y
    push = contact.depth / inverse_total
    a.x -= push * inverse_a * normal_x
    a.y -= push * inverse_a * normal_y
    b.x += push * inverse_b * normal_x
    b.y += push * inverse_b * normal_y
