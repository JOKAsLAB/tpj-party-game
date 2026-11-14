"""Hockey rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Callable, Sequence

from party.core.commands import PlayerIntent
from party.core.minigame import PLAYERS, Minigame
from party.minigames.hockey.state import (
    NO_POWERUP,
    NO_POWERUP_STATE,
    HockeyEvent,
    HockeyState,
    PaddleState,
    PowerUpState,
    PuckState,
)
from party.minigames.hockey.bytecode import run
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.powerups import POWERUPS, PowerUpSchedule
from party.physics.body import Body, Circle, Polygon
from party.physics.world import Contact

ARENA_WIDTH: float = 800.0  # world units; the left half is the first player's, the right the second's
ARENA_HEIGHT: float = 600.0
PUCK_RADIUS: float = 12.0
PADDLE_RADIUS: float = 30.0  # world units: two and a half pucks, a tenth of the arena's height across
PADDLE_WALL_GAP: float = 1.0  # world units the paddle keeps off the walls, so the physics never pushes it
PADDLE_REACH: float = PADDLE_RADIUS + PADDLE_WALL_GAP  # how close the paddle's centre comes to an edge
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
GOALS_TO_WIN: int = 5  # design.md: the first to score five goals wins the match
PUCK_MASS: float = 1.0
PADDLE_MASS: float = 10.0  # much heavier than the puck: the puck bounces off it as off a moving wall
PUCK_RESTITUTION: float = 0.9  # a hit keeps 90% of the closing speed; walls and paddles keep it all
PUCK_FRICTION: float = 20.0  # world units per second per second: ice, so a hard hit slides for long
WALL_THICKNESS: float = 100.0  # far more than the puck moves in a tick, so it cannot pass through
POWERUP_RADIUS: float = 14.0  # world units; the puck takes a power-up when their circles overlap


def _rectangle(width: float, height: float) -> Polygon:
    """A rectangle centred on its body."""
    half_width, half_height = width / 2, height / 2
    return Polygon((
        (-half_width, -half_height), (half_width, -half_height),
        (half_width, half_height), (-half_width, half_height),
    ))


PADDLE_SHAPE: Circle = Circle(PADDLE_RADIUS)  # round, like an air hockey mallet; shared by both


Wall = tuple[Polygon, float, float]  # a wall's shape, and where its body sits


def _walls() -> tuple[Wall, ...]:
    """Four static rectangles just outside the arena, overlapping at the corners. For now they
    close the arena all round; the goals come with the hockey rules."""
    half = WALL_THICKNESS / 2
    across = _rectangle(ARENA_WIDTH + 2 * WALL_THICKNESS, WALL_THICKNESS)
    along = _rectangle(WALL_THICKNESS, ARENA_HEIGHT + 2 * WALL_THICKNESS)
    return (
        (across, ARENA_WIDTH / 2, -half),
        (across, ARENA_WIDTH / 2, ARENA_HEIGHT + half),
        (along, -half, ARENA_HEIGHT / 2),
        (along, ARENA_WIDTH + half, ARENA_HEIGHT / 2),
    )


WALLS: tuple[Wall, ...] = _walls()  # for the physics and the debug view


def new_puck(x: float, y: float) -> Body:
    """A puck with the match's mass, bounce and ice friction. The AI's look ahead makes one too."""
    return Body(
        Circle(PUCK_RADIUS), x, y, mass=PUCK_MASS, restitution=PUCK_RESTITUTION, friction=PUCK_FRICTION,
    )


def add_arena(add: Callable[[Body], None]) -> None:
    """The walls and the obstacles, as static bodies, each handed to `add`: the match's
    `_add_body`, or the `add` of the world the AI's look ahead runs."""
    for shape, x, y in WALLS:
        add(Body(shape, x, y, is_static=True))
    for obstacle in ARENA_OBSTACLES:
        kind = obstacle.kind
        add(Body(
            kind.shape, obstacle.x, obstacle.y, angle=obstacle.angle,
            is_static=True, restitution=kind.restitution,
        ))


class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body. The paddle is round,
    so turning would change nothing: it reads only the stick and leaves the intent's turn alone."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y", "_speed_scale", "_boost_left")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2, mass=PADDLE_MASS)
        self._min_x: float = min_x + PADDLE_REACH
        self._max_x: float = max_x - PADDLE_REACH
        self._min_y: float = PADDLE_REACH
        self._max_y: float = ARENA_HEIGHT - PADDLE_REACH
        self._speed_scale: float = 1.0  # a power-up may change it for a while
        self._boost_left: float = 0.0  # seconds

    def boost(self, scale: float, seconds: float) -> None:
        """Multiply the paddle's speed by `scale` for `seconds`; a power-up's program asks for it."""
        if not (math.isfinite(scale) and scale >= 0 and math.isfinite(seconds) and seconds >= 0):
            raise ValueError(f"a boost needs finite, non-negative scale and seconds, got {scale}, {seconds}")
        self._speed_scale, self._boost_left = scale, seconds

    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        top_speed = PADDLE_SPEED * self._speed_scale
        speed = top_speed / stick if stick > 1.0 else top_speed  # a diagonal is no faster
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, self._min_x, self._max_x, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, self._min_y, self._max_y, dt)
        if self._boost_left > 0.0:
            self._boost_left -= dt
            if self._boost_left <= 0.0:
                self._speed_scale = 1.0

    def confine(self) -> None:
        """Keep the paddle in its own half after the puck has pushed it; against an edge it stops."""
        body = self.body
        x = min(max(body.x, self._min_x), self._max_x)
        y = min(max(body.y, self._min_y), self._max_y)
        if x != body.x:
            body.x, body.vx = x, 0.0
        if y != body.y:
            body.y, body.vy = y, 0.0

    def snapshot(self) -> PaddleState:
        body = self.body
        return PaddleState(body.x, body.y, body.angle)


def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    """The velocity on one axis, cut so that this step ends at the edge at most. The physics moves
    a body before it undoes overlaps, so a paddle let past the edge would sink into the wall, be
    pushed back out, and shake against it."""
    return min(max(velocity, (low - position) / dt), (high - position) / dt)


class HockeySimulation(Minigame[HockeyState, HockeyEvent]):
    """The hockey minigame. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass
    Sandbox, P4 pp.28-29), and reach the physics world, the events and the score only through the
    base's operations; the bodies are the hockey's own. The paddles move, and the puck slides and
    bounces off them, the walls and the obstacles from obstacles.json; goals come with the hockey
    rules."""

    __slots__ = (
        "_puck", "_paddles", "_powerups", "_powerup", "_powerup_wait", "_next_spot", "_next_kind", "_hitter",
    )

    def __init__(self, powerups: PowerUpSchedule = POWERUPS) -> None:
        super().__init__(HockeyEvent(0), GOALS_TO_WIN)
        half = ARENA_WIDTH / 2
        self._puck: Body = new_puck(half, ARENA_HEIGHT / 2)
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._powerups: PowerUpSchedule = powerups
        self._powerup: PowerUpState = NO_POWERUP_STATE
        self._powerup_wait: float = powerups.every_seconds
        self._next_spot: int = 0
        self._next_kind: int = 0
        self._hitter: int | None = None  # the seat whose paddle last hit the puck
        self._add_body(self._puck)
        for paddle in self._paddles:
            self._add_body(paddle.body)
        add_arena(self._add_body)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of hockey: the paddles follow their intents, the physics moves everything, the
        paddles go back inside their halves, and the power-up appears or is taken."""
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._emit(self._puck_hits(self._step_physics(dt)))
        for paddle in self._paddles:
            paddle.confine()
        self._emit(self._update_powerup(dt))

    def _puck_hits(self, contacts: Sequence[Contact]) -> HockeyEvent:
        """What the puck hit this tick, from the physics contacts: the static bodies are the walls
        and the obstacles, which count as walls, and the only other moving bodies are paddles."""
        events = HockeyEvent(0)
        puck = self._puck
        for contact in contacts:
            if contact.a is puck or contact.b is puck:
                other = contact.b if contact.a is puck else contact.a
                if other.is_static:
                    events |= HockeyEvent.PUCK_HIT_WALL
                    continue
                events |= HockeyEvent.PUCK_HIT_PADDLE
                for seat, paddle in enumerate(self._paddles):
                    if other is paddle.body:
                        self._hitter = seat
        return events

    def _update_powerup(self, dt: float) -> HockeyEvent:
        """One power-up at a time. It appears `every_seconds` after the last one was taken, at the
        next spot and with the next kind, in turn, so both PCs and the tests see the same. The
        puck takes it when they overlap, once somebody has hit the puck, and its program runs on
        the stack VM (Bytecode, P4 p.27)."""
        powerup = self._powerup
        if powerup.kind == NO_POWERUP:
            self._powerup_wait -= dt
            if self._powerup_wait <= 0.0:
                schedule = self._powerups
                x, y = schedule.spots[self._next_spot]
                self._powerup = PowerUpState(self._next_kind + 1, x, y)
                self._next_spot = (self._next_spot + 1) % len(schedule.spots)
                self._next_kind = (self._next_kind + 1) % len(schedule.kinds)
            return HockeyEvent(0)
        puck, hitter = self._puck, self._hitter
        reach = PUCK_RADIUS + POWERUP_RADIUS
        if hitter is None or math.hypot(puck.x - powerup.x, puck.y - powerup.y) >= reach:
            return HockeyEvent(0)
        run(self._powerups.kinds[powerup.kind - 1].code, _Effects(puck, self._paddles, hitter))
        self._powerup = NO_POWERUP_STATE
        self._powerup_wait = self._powerups.every_seconds
        return HockeyEvent.POWERUP_TAKEN

    def _snapshot(self, tick: int, events: HockeyEvent) -> HockeyState:
        puck = self._puck
        left, right = self._paddles
        return HockeyState(
            tick,
            events,
            self._score,
            self._outcome,
            PuckState(puck.x, puck.y, puck.vx, puck.vy),
            (left.snapshot(), right.snapshot()),
            self._powerup,
        )


class _Effects:
    """The game side of a power-up's program (`PowerUpTarget` in bytecode.py): the puck's velocity
    and the paddles' speed, and who hit the puck last. Made only when a power-up is taken."""

    __slots__ = ("_puck", "_paddles", "_hitter")

    def __init__(self, puck: Body, paddles: tuple[Paddle, Paddle], hitter: int) -> None:
        self._puck: Body = puck
        self._paddles: tuple[Paddle, Paddle] = paddles
        self._hitter: int = hitter

    def puck_vx(self) -> float:
        return self._puck.vx

    def puck_vy(self) -> float:
        return self._puck.vy

    def set_puck_velocity(self, vx: float, vy: float) -> None:
        self._puck.vx, self._puck.vy = vx, vy

    def hitter(self) -> int:
        return self._hitter

    def rival(self) -> int:
        return PLAYERS - 1 - self._hitter

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None:
        if not 0 <= player < PLAYERS:
            raise ValueError(f"player must be in [0, {PLAYERS - 1}], got {player}")
        self._paddles[player].boost(scale, seconds)
