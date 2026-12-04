"""Pinta rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Sequence

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS, Minigame
from party.core.state import PERCENT_MAX
from party.minigames.paint.arena import ARENA_HEIGHT, ARENA_WIDTH, CELL_SIZE, START, Arena, Block, generate_arena
from party.minigames.paint.drops import Drops, Paint, fly, land
from party.minigames.paint.player import PLAYER_RADIUS, Painter
from party.minigames.paint.shots import SHOTS, Shot
from party.minigames.paint.state import (
    CELLS,
    COLUMNS,
    INKS,
    MAX_DROPS,
    OPEN_SEED,
    ROWS,
    USUAL_SHOT,
    BallState,
    DropState,
    PaintEvent,
    PaintState,
    PickupState,
    PlayerState,
    paint_of,
)
from party.physics.body import Body, Circle, Polygon
from party.physics.world import GRAVITY, time_to_land

SHOTS.check_spots(ARENA_WIDTH, ARENA_HEIGHT)  # a pick-up spot off the floor stops the game while it loads
MATCH_SECONDS: int = 60  # design.md: after 60 s the larger area wins
MATCH_TICKS: int = MATCH_SECONDS * TICK_RATE  # the time counts ticks, which the loop keeps at TICK_RATE
MIN_RANGE: float = 80.0  # world units a tap reaches: past the player's own feet
MAX_RANGE: float = 400.0  # a full charge: half the arena's width
BALL_MASS: float = 0.1  # a ball that lands on a player barely nudges it, in the step it lands
PICKUP_RADIUS: float = 14.0  # world units: a pick-up on the floor, as the renderer draws it
PICKUP_REACH: float = PLAYER_RADIUS + PICKUP_RADIUS  # a player whose centre is this close takes it
PICKUP_TICKS: int = round(SHOTS.every_seconds * TICK_RATE)  # from the start, or the last taken, to the next
DROP_REACH: float = 70.0  # world units from the splat's centre where a drop lands: past the splat's edge
DROP_LAUNCH_SPEED: float = 160.0  # world units per second upwards: a short hop, under a ball's height
DROP_FLIGHT_SECONDS: float = time_to_land(0.0, DROP_LAUNCH_SPEED, GRAVITY)  # 0.33 s
DROP_SPEED: float = DROP_REACH / DROP_FLIGHT_SECONDS  # along the floor, to land DROP_REACH away
DROP_SPLAT_RADIUS: float = 15.0  # a drop paints the 1 to 4 cells whose centre is this close


def cell_at(x: float, y: float) -> int:
    """The index in the floor of the cell under (x, y), row by row from the top left."""
    return int(y // CELL_SIZE) * COLUMNS + int(x // CELL_SIZE)


def shot_range(charge: float) -> float:
    """How far a shot lands from its player, from MIN_RANGE for a tap (charge 0) to MAX_RANGE for a
    full charge (1), in a straight line between them."""
    return MIN_RANGE + (MAX_RANGE - MIN_RANGE) * charge


def landing_point(player: PlayerState) -> tuple[float, float]:
    """Where a shot let go now would land: its range, along the aim. The renderer marks it while the
    player charges."""
    reach = shot_range(player.charge)
    return player.x + reach * math.cos(player.aim), player.y + reach * math.sin(player.aim)


def _block_body(block: Block) -> Body:
    """A block as a static rectangle of the physics world, centred on the block."""
    half_width, half_height = block.width * CELL_SIZE / 2, block.height * CELL_SIZE / 2
    corners = (
        (-half_width, -half_height), (half_width, -half_height), (half_width, half_height), (-half_width, half_height),
    )
    x, y = block.column * CELL_SIZE + half_width, block.row * CELL_SIZE + half_height
    return Body(Polygon(corners), x, y, is_static=True)


def _inside(x: float, y: float) -> bool:
    """Whether (x, y) is on the arena's floor, its edges included."""
    return 0.0 <= x <= ARENA_WIDTH and 0.0 <= y <= ARENA_HEIGHT


class PaintSimulation(Minigame[PaintState, PaintEvent]):
    """The Pinta a arena. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass
    Sandbox, P4 pp.28-29). The players move, aim and charge; a shot is a ball that flies in an arc
    in the physics world (ballistics, ficha; ADR 0036) and paints the floor round the spot where it
    lands, over any paint already there, and splashes drops that fly a short arc each and paint
    where they land. The arena's blocks come from a seed (`generate_arena`, PCG, P10; ADR 0046):
    they stop the players, as static bodies of the physics world, while the balls and the drops fly
    over them, and no paint covers them. The score is each seat's share of the floor that can be
    painted, in percent, and after MATCH_SECONDS the match ends: the larger share wins, and level shares draw (ADR 0037). Each ball
    is an object of its own, a Body of the physics world; the drops, many more and all alike, are an
    Entity Component System of arrays, `Drops`, run by its systems `fly` and `land` (P9 pp.7-8,
    ADR 0040)."""

    __slots__ = (
        "_painters", "_flying", "_drops", "_drip", "_floor", "_painted", "_floor_bytes", "_ticks_left",
        "_pickup", "_pickup_wait", "_pickups_made", "_arena",
    )

    def __init__(self, seed: int = OPEN_SEED) -> None:
        """`seed` gives the arena's blocks: the same seed, the same arena on every PC."""
        super().__init__(PaintEvent(0))
        self._arena: Arena = generate_arena(seed)
        self._painters: tuple[Painter, Painter] = (
            Painter(*START[0], ARENA_WIDTH, ARENA_HEIGHT, SHOTS.prototypes[USUAL_SHOT]),
            Painter(*START[1], ARENA_WIDTH, ARENA_HEIGHT, SHOTS.prototypes[USUAL_SHOT]),
        )
        self._flying: dict[Body, Shot] = {}  # each ball in the air and its shot, a clone, oldest first
        self._drops: Drops = Drops(MAX_DROPS)  # the state has a slot for each
        self._drip: Paint = self._drop_paints  # made once: `land` calls it for every drop that lands
        self._floor: bytearray = bytearray(CELLS)  # who painted each cell last; NO_PAINT if nobody
        self._painted: list[int] = [0] * PLAYERS  # cells of each seat's paint, kept as they change
        self._floor_bytes: bytes = bytes(self._floor)  # the floor the last state showed
        self._ticks_left: int = MATCH_TICKS
        self._pickup: PickupState | None = None  # the pick-up on the floor, if any
        self._pickup_wait: int = PICKUP_TICKS  # ticks until the next pick-up shows, while there is none
        self._pickups_made: int = 0  # the next one's spot and kind follow, in turn
        for painter in self._painters:
            self._add_body(painter.body)
        for block in self._arena.blocks:
            self._add_body(_block_body(block))

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of the Pinta: the players follow their intents and may shoot, the physics moves
        everything, the drops fly and those that landed paint, every ball that landed paints, splashes
        and leaves the world, the players go back inside the arena, the score follows the floor, and
        the clock runs down to the end. A splash's drops start to fly on the next tick. A pick-up
        shows, or is taken, once the players are where they end the tick."""
        for seat, (painter, intent) in enumerate(zip(self._painters, intents)):
            charge = painter.update(intent, dt)
            if charge is not None:
                self._shoot(seat, painter, charge)
        self._step_physics(dt)
        fly(self._drops, GRAVITY, dt)
        if land(self._drops, self._drip):
            self._emit(PaintEvent.DRIP)
        for ball in self._landings():
            shot = self._flying.pop(ball)
            self._splat(ball.x, ball.y, shot.seat, shot.splat_radius)
            self._splash(ball.x, ball.y, shot)
            self._remove_body(ball)
            self._emit(PaintEvent.SPLAT)
        for painter in self._painters:
            painter.confine()
        self._offer_pickup()
        first, second = self._painted
        paintable = self._arena.paintable
        self._set_score(first * PERCENT_MAX // paintable, second * PERCENT_MAX // paintable)
        self._ticks_left -= 1
        if self._ticks_left == 0:
            self._end_match()

    def _shoot(self, seat: int, painter: Painter, charge: float) -> None:
        """A ball leaves the player's centre, with the shot its launcher makes, a clone of the kind it
        holds (Prototype, P4 pp.15-17): up at the shot's launch speed, and along the aim at the speed
        that lands it `shot_range(charge)` away. Every ball of a kind flies as long, so the range is
        the speed along the ground times that time (ballistics, ficha)."""
        body = painter.body
        shot = painter.launcher.shoot(seat)
        speed = shot_range(charge) / shot.flight_seconds
        angle = painter.aim.angle
        ball = Body(
            Circle(shot.ball_radius), body.x, body.y,
            vx=speed * math.cos(angle), vy=speed * math.sin(angle), mass=BALL_MASS, vz=shot.launch_speed,
        )
        self._flying[ball] = shot
        self._add_body(ball)
        self._emit(PaintEvent.SHOT)

    def _splash(self, x: float, y: float, shot: Shot) -> None:
        """A drop for each of the shot's directions leaves (x, y), the spot where its ball landed, to
        land DROP_REACH away. A drop that would land off the floor is not made, and neither is one that
        finds the arrays full: that splash has fewer drops."""
        if not _inside(x, y):
            return
        for cos, sin in shot.directions:
            if not _inside(x + DROP_REACH * cos, y + DROP_REACH * sin):
                continue
            if not self._drops.add(shot.seat, x, y, DROP_SPEED * cos, DROP_SPEED * sin, DROP_LAUNCH_SPEED):
                return

    def _offer_pickup(self) -> None:
        """With no pick-up on the floor, count down to the next one, which shows at the next spot
        with the next kind but the usual one, in turn. With one, the first player within
        PICKUP_REACH takes it: its launcher holds that kind for SHOTS.lasts_seconds."""
        pickup = self._pickup
        if pickup is None:
            self._pickup_wait -= 1
            if self._pickup_wait == 0:
                made = self._pickups_made
                x, y = SHOTS.spots[made % len(SHOTS.spots)]
                kind = 1 + made % (len(SHOTS.prototypes) - 1)
                self._pickup = PickupState(kind, round(x), round(y))
                self._pickups_made = made + 1
            return
        for painter in self._painters:
            body = painter.body
            if math.hypot(body.x - pickup.x, body.y - pickup.y) <= PICKUP_REACH:
                painter.launcher.load(SHOTS.prototypes[pickup.kind], SHOTS.lasts_seconds)
                self._pickup = None
                self._pickup_wait = PICKUP_TICKS
                return

    def _drop_paints(self, x: float, y: float, seat: int) -> None:
        """What a drop does when it lands: a small splat."""
        self._splat(x, y, seat, DROP_SPLAT_RADIUS)

    def _splat(self, x: float, y: float, seat: int, radius: float) -> None:
        """Paint with `seat`'s colour every cell of the arena whose centre is within `radius` of
        (x, y), and keep each seat's count of cells right: a cell taken from the other seat is one
        less for its owner, which the cell's Ink says (Flyweight, P4 pp.8-11). A cell under a block
        is skipped. Only the cells in the square round the circle are looked at."""
        paint = paint_of(seat)
        floor, painted, blocked = self._floor, self._painted, self._arena.blocked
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
                if before == paint or blocked[cell]:
                    continue
                owner = INKS[before].owner
                if owner is not None:
                    painted[owner] -= 1
                painted[seat] += 1
                floor[cell] = paint

    def _snapshot(self, tick: int, events: PaintEvent) -> PaintState:
        """The tick's state. The floor's bytes are copied only on a tick that painted something;
        the other ticks share the last copy, which nobody can change. The drops leave their arrays
        rounded to whole world units, as the state carries them."""
        if events & (PaintEvent.SPLAT | PaintEvent.DRIP):
            self._floor_bytes = bytes(self._floor)
        left, right = self._painters
        balls = tuple(BallState(shot.seat, ball.x, ball.y, ball.z, shot.kind) for ball, shot in self._flying.items())
        d = self._drops
        drops = tuple(DropState(d.seat[i], round(d.x[i]), round(d.y[i]), round(d.z[i])) for i in range(d.count))
        return PaintState(
            tick, events, self._score, self._outcome,
            (left.snapshot(), right.snapshot()), self._ticks_left, balls, drops, self._floor_bytes, self._pickup,
            self._arena.seed,
        )
