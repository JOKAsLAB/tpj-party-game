"""The physics world: owns the bodies and moves them one step at a time."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body, Circle, Point
from party.physics.collision import collide, time_of_impact

CONTINUOUS_TRAVEL: float = 0.5  # radii a circle may move in a step before it is checked for tunneling
GRAVITY: float = 980.0  # world units per second squared: the Earth's g if a world unit were a centimetre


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

    __slots__ = ("_bodies", "_contacts", "_gravity", "_landings", "_travel")

    def __init__(self, gravity: float = GRAVITY) -> None:
        if not (math.isfinite(gravity) and gravity > 0):
            raise ValueError(f"gravity must be positive and finite, got {gravity}")
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []
        self._gravity: float = gravity
        self._landings: list[Body] = []
        self._travel: list[float] = []  # how long each body moves this step; reused

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies

    @property
    def landings(self) -> Sequence[Body]:
        """The bodies that reached the ground in the last step, in a list that is reused on the
        next step. The minigame decides what a landing does: the Pinta splashes, the petanca
        rolls (ADR 0036)."""
        return self._landings

    def landing(self, body: Body) -> Point:
        """Where `body` will touch the ground if nothing changes its course: where its shadow
        will be when it lands (ballistics, ficha). In the air nothing slows it down sideways, so
        it is the position plus the velocity times the time to land. A body on the ground is
        already there."""
        time = time_to_land(body.z, body.vz, self._gravity)
        return body.x + body.vx * time, body.y + body.vy * time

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
        impact, so it cannot pass through anything. A body in the air has no friction and touches
        nothing: gravity changes its height, and it moves only up to the moment it lands. Returns
        this step's contacts in a list that is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        bodies = self._bodies
        self._landings.clear()
        for body in bodies:
            if not (body.is_static or body.is_airborne):
                _apply_friction(body, dt)
        travel = self._travel
        travel.clear()
        for body in bodies:
            travel.append(self._first_impact(body, dt))
        for body, time in zip(bodies, travel):
            if body.is_static:
                continue
            if body.is_airborne:
                time = self._fly(body, dt)
            body.x += body.vx * time
            body.y += body.vy * time
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts

    def _fly(self, body: Body, dt: float) -> float:
        """Ballistics (ficha): z'' = -g. The formulas for a constant acceleration, z + vz·t - g·t²/2
        and vz - g·t, are exact, so after any number of steps the height is the parabola's,
        whatever dt is, and the body lands where `landing` said (ADR 0036). A body that reaches the
        ground in this step lands at that moment, with no vertical speed, joins `landings` and
        stops for the rest of the step, like a fast circle at its time of impact (P6 pp.17-18).
        Returns how long it moved."""
        gravity = self._gravity
        time = time_to_land(body.z, body.vz, gravity)
        if time > dt:
            z = body.z + (body.vz - gravity * dt / 2) * dt
            if z > 0.0:
                body.z = z
                body.vz -= gravity * dt
                return dt
            time = dt  # rounding put the ground a hair before the end of the step
        body.z = 0.0
        body.vz = 0.0
        self._landings.append(body)
        return time

    def _first_impact(self, body: Body, dt: float) -> float:
        """How long `body` moves this step: all of dt, or only up to its first time of impact if
        it is a circle that moves fast enough, against something, to pass through it (continuous
        collision detection, P6 pp.17-18). Slower bodies are left to the discrete test, and bodies
        in the air touch nothing."""
        shape = body.shape
        if body.is_static or body.is_airborne or not isinstance(shape, Circle):
            return dt
        reach = shape.radius * CONTINUOUS_TRAVEL
        earliest = dt
        for other in self._bodies:
            if other is body or other.is_airborne:
                continue
            if math.hypot(body.vx - other.vx, body.vy - other.vy) * dt <= reach:
                continue
            impact = time_of_impact(body, shape.radius, other, dt)
            if impact is not None and impact < earliest:
                earliest = impact
        return earliest

    def _find_contacts(self) -> None:
        """Test every pair once: O(n²) (P6 p.4). Hockey and petanca have about ten bodies, so no
        broad phase yet; the narrow phase (`collide`) checks each pair. A body in the air flies
        over the others (ADR 0036)."""
        contacts = self._contacts
        contacts.clear()
        bodies = self._bodies
        count = len(bodies)
        for i in range(count):
            a = bodies[i]
            if a.is_airborne:
                continue
            for j in range(i + 1, count):
                b = bodies[j]
                if (a.is_static and b.is_static) or b.is_airborne:
                    continue
                hit = collide(a, b)
                if hit is not None:
                    contacts.append(Contact(a, b, *hit))


def time_to_land(z: float, vz: float, gravity: float) -> float:
    """How long a body at height `z`, going up at `vz`, takes to reach the ground: the positive
    root of z + vz·t - g·t²/2 = 0 (ballistics, ficha). Launched from the ground, it is 2·vz / g.
    A body on the ground that is not leaving it gives 0."""
    return (vz + math.sqrt(vz * vz + 2.0 * gravity * z)) / gravity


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
