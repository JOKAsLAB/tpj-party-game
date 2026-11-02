"""The physics world: owns the bodies and moves them one step at a time."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body, Circle

SAME_CENTRE_NORMAL: tuple[float, float] = (1.0, 0.0)  # any unit vector will do when the centres meet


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
        """One step: friction changes the velocity, then the velocity moves the body (semi-implicit
        Euler), then the hits are found and resolved. Returns this step's contacts in a list that
        is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        for body in self._bodies:
            if not body.is_static:
                _apply_friction(body, dt)
                body.x += body.vx * dt
                body.y += body.vy * dt
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts

    def _find_contacts(self) -> None:
        """Test every pair once: O(n²) (P6 p.4). Hockey and petanca have about ten bodies, so no
        broad phase yet. Only circle pairs for now; circles against polygons come with SAT."""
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
                if isinstance(a.shape, Circle) and isinstance(b.shape, Circle):
                    contact = _circle_contact(a, a.shape.radius, b, b.shape.radius)
                    if contact is not None:
                        contacts.append(contact)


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


def _circle_contact(a: Body, a_radius: float, b: Body, b_radius: float) -> Contact | None:
    """Narrow phase for two circles (P6 p.9): they overlap when their centres are closer than
    the sum of the radii. Squared distances first, so pairs far apart need no square root."""
    dx = b.x - a.x
    dy = b.y - a.y
    reach = a_radius + b_radius
    distance_squared = dx * dx + dy * dy
    if distance_squared >= reach * reach:
        return None
    distance = math.sqrt(distance_squared)
    if distance == 0.0:
        normal_x, normal_y = SAME_CENTRE_NORMAL
    else:
        normal_x, normal_y = dx / distance, dy / distance
    return Contact(a, b, normal_x, normal_y, reach - distance)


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
