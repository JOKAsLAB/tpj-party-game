"""Pinta rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Sequence

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS, Minigame
from party.core.state import PERCENT_MAX
from party.minigames.paint.drops import Drops, Paint, fly, land
from party.minigames.paint.state import (
    CELLS,
    COLUMNS,
    MAX_DROPS,
    ROWS,
    BallState,
    DropState,
    PaintEvent,
    PaintState,
    PlayerState,
    paint_of,
)
from party.physics.body import Body, Circle
from party.physics.world import GRAVITY, time_to_land

CELL_SIZE: float = 20.0  # world units per cell of the floor's grid
ARENA_WIDTH: float = COLUMNS * CELL_SIZE  # 800, as the hockey's: the same window
ARENA_HEIGHT: float = ROWS * CELL_SIZE  # 600
MATCH_SECONDS: int = 60  # design.md: after 60 s the larger area wins
MATCH_TICKS: int = MATCH_SECONDS * TICK_RATE  # the time counts ticks, which the loop keeps at TICK_RATE
PLAYER_RADIUS: float = 18.0  # world units
PLAYER_MASS: float = 1.0
PLAYER_SPEED: float = 220.0  # world units per second at full stick
PLAYER_RESTITUTION: float = 0.0  # two players that meet stop against each other instead of bouncing
AIM_SPEED: float = 3.0  # radians per second at full turn: half a turn in about a second
CHARGE_SECONDS: float = 1.0  # holding the charge this long reaches the full range
MIN_RANGE: float = 80.0  # world units a tap reaches: past the player's own feet
MAX_RANGE: float = 400.0  # a full charge: half the arena's width
LAUNCH_SPEED: float = 400.0  # world units per second upwards, the same for every shot
FLIGHT_SECONDS: float = time_to_land(0.0, LAUNCH_SPEED, GRAVITY)  # 0.82 s: every ball flies as long
SHOT_COOLDOWN: float = 0.25  # seconds between two shots: so at most MAX_BALLS_PER_SEAT balls of a seat fly at once
BALL_RADIUS: float = 6.0
BALL_MASS: float = 0.1  # a ball that lands on a player barely nudges it, in the step it lands
SPLAT_RADIUS: float = 40.0  # world units round the landing point that the paint covers: about 13 cells
DROPS_PER_SPLASH: int = 6  # drops a landing ball throws, evenly round it
DROP_REACH: float = 70.0  # world units from the splat's centre where a drop lands: past the splat's edge
DROP_LAUNCH_SPEED: float = 160.0  # world units per second upwards: a short hop, under a ball's height
DROP_FLIGHT_SECONDS: float = time_to_land(0.0, DROP_LAUNCH_SPEED, GRAVITY)  # 0.33 s
DROP_SPEED: float = DROP_REACH / DROP_FLIGHT_SECONDS  # along the floor, to land DROP_REACH away
DROP_SPLAT_RADIUS: float = 15.0  # a drop paints the 1 to 4 cells whose centre is this close
# The directions of a splash's drops along the floor, as (cos, sin): one every 360° / DROPS_PER_SPLASH.
DROP_DIRECTIONS: tuple[tuple[float, float], ...] = tuple(
    (math.cos(math.tau * k / DROPS_PER_SPLASH), math.sin(math.tau * k / DROPS_PER_SPLASH))
    for k in range(DROPS_PER_SPLASH)
)
# Where each seat starts, and where it aims: x, y and the angle (radians, clockwise on screen from the right).
START: tuple[tuple[float, float, float], tuple[float, float, float]] = (
    (ARENA_WIDTH / 4, ARENA_HEIGHT / 2, 0.0),
    (ARENA_WIDTH * 3 / 4, ARENA_HEIGHT / 2, math.pi),
)


def cell_at(x: float, y: float) -> int:
    """The index in the floor of the cell under (x, y), row by row from the top left."""
    return int(y // CELL_SIZE) * COLUMNS + int(x // CELL_SIZE)


def shot_range(charge: float) -> float:
    """How far a shot lands from its player, from MIN_RANGE for a tap (charge 0) to MAX_RANGE for a
    full charge (1), in a straight line between them."""
    return MIN_RANGE + (MAX_RANGE - MIN_RANGE) * charge


def landing_point(player: PlayerState) -> tuple[float, float]:
    """Where a shot let go now would land: its range, along the aim. The renderer marks it while the
    player charges, and the AI aims with it."""
    reach = shot_range(player.charge)
    return player.x + reach * math.cos(player.aim), player.y + reach * math.sin(player.aim)


def _inside(x: float, y: float) -> bool:
    """Whether (x, y) is on the arena's floor, its edges included."""
    return 0.0 <= x <= ARENA_WIDTH and 0.0 <= y <= ARENA_HEIGHT


def _wrap(angle: float) -> float:
    """The same direction, in (-pi, pi]: the aim never grows without end after many turns."""
    return math.remainder(angle, math.tau)


def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    """The velocity on one axis, cut so that this step ends at the edge at most. There are no walls:
    the player stops at the edge of the arena instead of being pushed back from it."""
    return min(max(velocity, (low - position) / dt), (high - position) / dt)


class Painter:
    """A player of the Pinta. Update Method (P4 pp.25-26): every tick the simulation calls `update`,
    which turns the player's intent into motion, a new aim and a charge; the physics then moves the
    body. A shot is the simulation's to make, because the ball goes into the world: `update` only
    says how charged the shot it wants is."""

    __slots__ = ("body", "aim", "_charged", "_cooldown")

    def __init__(self, x: float, y: float, aim: float) -> None:
        self.body: Body = Body(Circle(PLAYER_RADIUS), x, y, mass=PLAYER_MASS, restitution=PLAYER_RESTITUTION)
        self.aim: float = aim
        self._charged: float = 0.0  # seconds the charge has been held, up to CHARGE_SECONDS
        self._cooldown: float = 0.0  # seconds before this player may shoot again

    @property
    def charge(self) -> float:
        """How far the charge has got, from 0 to 1."""
        return self._charged / CHARGE_SECONDS

    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        """Move, turn and charge as the intent says. Returns the charge of the shot to make this
        tick, or None. A release shoots with the charge held so far, a tap with none; a release
        during the cooldown is lost, and the charge with it, as the key went up."""
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PLAYER_SPEED / stick if stick > 1.0 else PLAYER_SPEED  # a diagonal is no faster
        reach = PLAYER_RADIUS
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, reach, ARENA_WIDTH - reach, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, reach, ARENA_HEIGHT - reach, dt)
        self.aim = _wrap(self.aim + intent.turn * AIM_SPEED * dt)
        self._cooldown = max(self._cooldown - dt, 0.0)
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        if not intent.released:
            return None
        charge = self.charge
        self._charged = 0.0
        if self._cooldown > 0.0:
            return None
        self._cooldown = SHOT_COOLDOWN
        return charge

    def confine(self) -> None:
        """Back inside the arena after the other player has pushed this one; against an edge it stops."""
        body = self.body
        x = min(max(body.x, PLAYER_RADIUS), ARENA_WIDTH - PLAYER_RADIUS)
        y = min(max(body.y, PLAYER_RADIUS), ARENA_HEIGHT - PLAYER_RADIUS)
        if x != body.x:
            body.x, body.vx = x, 0.0
        if y != body.y:
            body.y, body.vy = y, 0.0

    def snapshot(self) -> PlayerState:
        body = self.body
        return PlayerState(body.x, body.y, self.aim, self.charge)


class PaintSimulation(Minigame[PaintState, PaintEvent]):
    """The Pinta a arena. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass
    Sandbox, P4 pp.28-29). The players move, aim and charge; a shot is a ball that flies in an arc
    in the physics world (ballistics, ficha; ADR 0036) and paints the floor round the spot where it
    lands, over any paint already there, and splashes drops that fly a short arc each and paint
    where they land. The score is each seat's share of the floor in percent, and after
    MATCH_SECONDS the match ends: the larger share wins, and level shares draw (ADR 0037). Each ball
    is an object of its own, a Body of the physics world; the drops, many more and all alike, are an
    Entity Component System of arrays, `Drops`, run by its systems `fly` and `land` (P9 pp.7-8,
    ADR 0040)."""

    __slots__ = ("_painters", "_flying", "_drops", "_drip", "_floor", "_painted", "_floor_bytes", "_ticks_left")

    def __init__(self) -> None:
        super().__init__(PaintEvent(0))
        self._painters: tuple[Painter, Painter] = (Painter(*START[0]), Painter(*START[1]))
        self._flying: dict[Body, int] = {}  # each ball in the air and its seat, oldest first
        self._drops: Drops = Drops(MAX_DROPS)  # the state has a slot for each
        self._drip: Paint = self._drop_paints  # made once: `land` calls it for every drop that lands
        self._floor: bytearray = bytearray(CELLS)  # who painted each cell last; NO_PAINT if nobody
        self._painted: list[int] = [0] * PLAYERS  # cells of each seat's paint, kept as they change
        self._floor_bytes: bytes = bytes(self._floor)  # the floor the last state showed
        self._ticks_left: int = MATCH_TICKS
        for painter in self._painters:
            self._add_body(painter.body)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of the Pinta: the players follow their intents and may shoot, the physics moves
        everything, the drops fly and those that landed paint, every ball that landed paints, splashes
        and leaves the world, the players go back inside the arena, the score follows the floor, and
        the clock runs down to the end. A splash's drops start to fly on the next tick."""
        for seat, (painter, intent) in enumerate(zip(self._painters, intents)):
            charge = painter.update(intent, dt)
            if charge is not None:
                self._shoot(seat, painter, charge)
        self._step_physics(dt)
        fly(self._drops, GRAVITY, dt)
        if land(self._drops, self._drip):
            self._emit(PaintEvent.DRIP)
        for ball in self._landings():
            seat = self._flying.pop(ball)
            self._splat(ball.x, ball.y, seat, SPLAT_RADIUS)
            self._splash(ball.x, ball.y, seat)
            self._remove_body(ball)
            self._emit(PaintEvent.SPLAT)
        for painter in self._painters:
            painter.confine()
        first, second = self._painted
        self._set_score(first * PERCENT_MAX // CELLS, second * PERCENT_MAX // CELLS)
        self._ticks_left -= 1
        if self._ticks_left == 0:
            self._end_match()

    def _shoot(self, seat: int, painter: Painter, charge: float) -> None:
        """A ball leaves the player's centre, up at LAUNCH_SPEED and along the aim at the speed that
        lands it `shot_range(charge)` away: every ball flies FLIGHT_SECONDS, so the range is the
        speed along the ground times that time (ballistics, ficha)."""
        body = painter.body
        speed = shot_range(charge) / FLIGHT_SECONDS
        ball = Body(
            Circle(BALL_RADIUS), body.x, body.y,
            vx=speed * math.cos(painter.aim), vy=speed * math.sin(painter.aim), mass=BALL_MASS, vz=LAUNCH_SPEED,
        )
        self._flying[ball] = seat
        self._add_body(ball)
        self._emit(PaintEvent.SHOT)

    def _splash(self, x: float, y: float, seat: int) -> None:
        """A drop for each of DROP_DIRECTIONS leaves (x, y), the spot where a ball landed, to land
        DROP_REACH away. A drop that would land off the floor is not made, and neither is one that
        finds the arrays full: that splash has fewer drops."""
        if not _inside(x, y):
            return
        for cos, sin in DROP_DIRECTIONS:
            if not _inside(x + DROP_REACH * cos, y + DROP_REACH * sin):
                continue
            if not self._drops.add(seat, x, y, DROP_SPEED * cos, DROP_SPEED * sin, DROP_LAUNCH_SPEED):
                return

    def _drop_paints(self, x: float, y: float, seat: int) -> None:
        """What a drop does when it lands: a small splat."""
        self._splat(x, y, seat, DROP_SPLAT_RADIUS)

    def _splat(self, x: float, y: float, seat: int, radius: float) -> None:
        """Paint with `seat`'s colour every cell of the arena whose centre is within `radius` of
        (x, y), and keep each seat's count of cells right: a cell taken from the other seat is one
        less for it. Only the cells in the square round the circle are looked at."""
        paint = paint_of(seat)
        floor, painted = self._floor, self._painted
        radius_squared = radius * radius
        first_column = max(0, int((x - radius) // CELL_SIZE))
        last_column = min(COLUMNS - 1, int((x + radius) // CELL_SIZE))
        first_row = max(0, int((y - radius) // CELL_SIZE))
        last_row = min(ROWS - 1, int((y + radius) // CELL_SIZE))
        for row in range(first_row, last_row + 1):
            dy = (row + 0.5) * CELL_SIZE - y
            for column in range(first_column, last_column + 1):
                dx = (column + 0.5) * CELL_SIZE - x
                if dx * dx + dy * dy > radius_squared:
                    continue
                cell = row * COLUMNS + column
                before = floor[cell]
                if before == paint:
                    continue
                if before:
                    painted[before - 1] -= 1
                painted[seat] += 1
                floor[cell] = paint

    def _snapshot(self, tick: int, events: PaintEvent) -> PaintState:
        """The tick's state. The floor's bytes are copied only on a tick that painted something;
        the other ticks share the last copy, which nobody can change. The drops leave their arrays
        rounded to whole world units, as the state carries them."""
        if events & (PaintEvent.SPLAT | PaintEvent.DRIP):
            self._floor_bytes = bytes(self._floor)
        left, right = self._painters
        balls = tuple(BallState(seat, ball.x, ball.y, ball.z) for ball, seat in self._flying.items())
        d = self._drops
        drops = tuple(DropState(d.seat[i], round(d.x[i]), round(d.y[i]), round(d.z[i])) for i in range(d.count))
        return PaintState(
            tick, events, self._score, self._outcome,
            (left.snapshot(), right.snapshot()), self._ticks_left, balls, drops, self._floor_bytes,
        )
