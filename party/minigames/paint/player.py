"""A Pinta player, made of components: one for moving, one for aiming and one for shooting."""

import math

from party.core.commands import PlayerIntent
from party.minigames.paint.shots import Shot
from party.minigames.paint.state import PlayerState
from party.physics.body import Body, Circle

PLAYER_RADIUS: float = 18.0  # world units
PLAYER_MASS: float = 1.0
PLAYER_SPEED: float = 220.0  # world units per second at full stick
PLAYER_RESTITUTION: float = 0.0  # two players that meet stop against each other instead of bouncing
AIM_SPEED: float = 3.0  # radians per second at full turn: half a turn in about a second
CHARGE_SECONDS: float = 1.0  # holding the charge this long reaches the full range
SHOT_COOLDOWN: float = 0.25  # seconds between two shots: so at most MAX_BALLS_PER_SEAT balls of a seat fly at once


def _wrap(angle: float) -> float:
    """The same direction, in (-pi, pi]: the aim never grows without end after many turns."""
    return math.remainder(angle, math.tau)


def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    """The velocity on one axis, cut so that this step ends at the edge at most. There are no walls:
    the player stops at the edge of the arena instead of being pushed back from it."""
    return min(max(velocity, (low - position) / dt), (high - position) / dt)


class Movement:
    """Component (P4 pp.32-33) of the physics domain: it turns the stick of the intent into the
    velocity of the player's body, and keeps the body inside the arena. The physics world then moves
    the body; nothing else in the player touches it."""

    __slots__ = ("body", "_width", "_height")

    def __init__(self, body: Body, width: float, height: float) -> None:
        self.body: Body = body
        self._width: float = width  # the arena the body stays in
        self._height: float = height

    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PLAYER_SPEED / stick if stick > 1.0 else PLAYER_SPEED  # a diagonal is no faster
        reach = PLAYER_RADIUS
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, reach, self._width - reach, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, reach, self._height - reach, dt)

    def confine(self) -> None:
        """Back inside the arena after the other player has pushed this one; against an edge it stops."""
        body = self.body
        x = min(max(body.x, PLAYER_RADIUS), self._width - PLAYER_RADIUS)
        y = min(max(body.y, PLAYER_RADIUS), self._height - PLAYER_RADIUS)
        if x != body.x:
            body.x, body.vx = x, 0.0
        if y != body.y:
            body.y, body.vy = y, 0.0


class Aim:
    """Component (P4 pp.32-33) of the aim: the direction the player's shots go, turned by the
    intent. Radians, clockwise on screen from the right."""

    __slots__ = ("angle",)

    def __init__(self, angle: float) -> None:
        self.angle: float = angle

    def update(self, intent: PlayerIntent, dt: float) -> None:
        self.angle = _wrap(self.angle + intent.turn * AIM_SPEED * dt)


class Launcher:
    """Component (P4 pp.32-33) of the shooting: the charge, while the key is held, the cooldown
    between two shots, and the kind of shot the player holds, a prototype (P4 pp.15-17). It says
    how charged the shot to make is and makes the shot, a clone of the prototype, as the spawner of
    P4 p.17 does; the ball itself is the simulation's to make, because it goes into the physics
    world. A picked-up prototype lasts its time, and then the usual one comes back."""

    __slots__ = ("_charged", "_cooldown", "_usual", "prototype", "_holding")

    def __init__(self, usual: Shot) -> None:
        self._charged: float = 0.0  # seconds the charge has been held, up to CHARGE_SECONDS
        self._cooldown: float = 0.0  # seconds before this player may shoot again
        self._usual: Shot = usual
        self.prototype: Shot = usual  # what the next shot is a clone of
        self._holding: float = 0.0  # seconds left of a picked-up prototype

    def load(self, prototype: Shot, seconds: float) -> None:
        """Hold `prototype` for `seconds`, instead of the usual shot or of one picked up before."""
        self.prototype = prototype
        self._holding = seconds

    def shoot(self, seat: int) -> Shot:
        """The shot of a new ball of `seat`: a clone of the prototype held."""
        return self.prototype.clone(seat)

    @property
    def charge(self) -> float:
        """How far the charge has got, from 0 to 1."""
        return self._charged / CHARGE_SECONDS

    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        """Charge as the intent says. Returns the charge of the shot to make this tick, or None. A
        release shoots with the charge held so far, a tap with none; a release during the cooldown
        is lost, and the charge with it, as the key went up. A tick neither charging nor releasing
        loses the charge too: a pause or a lost focus sends the neutral intent, and the next tap
        must not shoot with the charge from before it."""
        self._cooldown = max(self._cooldown - dt, 0.0)
        if self._holding > 0.0:
            self._holding -= dt
            if self._holding <= 0.0:
                self.prototype = self._usual
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        elif not intent.released:
            self._charged = 0.0
        if not intent.released:
            return None
        charge = self.charge
        self._charged = 0.0
        if self._cooldown > 0.0:
            return None
        self._cooldown = SHOT_COOLDOWN
        return charge


class Painter:
    """A player of the Pinta, as an entity made of components (Component, P4 pp.32-33; the actor of
    P9 p.7): it has a body and three components, each of one domain, that do not know each other.
    `update` passes the intent to each of them in turn (Update Method, P4 pp.25-26). There is no
    graphics component: the simulation never draws, and the renderer reads the state (ADR 0008).
    There is no input component either: the intent the commands made is the input."""

    __slots__ = ("body", "movement", "aim", "launcher")

    def __init__(self, x: float, y: float, aim: float, width: float, height: float, usual: Shot) -> None:
        self.body: Body = Body(Circle(PLAYER_RADIUS), x, y, mass=PLAYER_MASS, restitution=PLAYER_RESTITUTION)
        self.movement: Movement = Movement(self.body, width, height)
        self.aim: Aim = Aim(aim)
        self.launcher: Launcher = Launcher(usual)

    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        """Move, turn and charge as the intent says; returns the charge of the shot to make this
        tick, or None (`Launcher.update`)."""
        self.movement.update(intent, dt)
        self.aim.update(intent, dt)
        return self.launcher.update(intent, dt)

    def confine(self) -> None:
        self.movement.confine()

    def snapshot(self) -> PlayerState:
        body = self.body
        launcher = self.launcher
        return PlayerState(body.x, body.y, self.aim.angle, launcher.charge, launcher.prototype.kind)
