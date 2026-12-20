"""Hockey rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Callable, Sequence

from party.core.commands import PlayerIntent
from party.core.minigame import PLAYERS, Minigame
from party.core.state import Outcome
from party.core.window import WINDOW_HEIGHT, WINDOW_WIDTH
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

ARENA_WIDTH: float = float(WINDOW_WIDTH)  # the rink fills the window; the left half is the first player's
ARENA_HEIGHT: float = float(WINDOW_HEIGHT)
PUCK_RADIUS: float = 12.0
PADDLE_RADIUS: float = 30.0  # world units: two and a half pucks, a tenth of the arena's height across
PADDLE_WALL_GAP: float = 1.0  # world units the paddle keeps off the walls, so the physics never pushes it
PADDLE_REACH: float = PADDLE_RADIUS + PADDLE_WALL_GAP  # how close the paddle's centre comes to an edge
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
GOALS_TO_WIN: int = 5  # design.md: the first to score five goals wins the match
GOAL_WIDTH: float = 200.0  # a third of the short wall; a paddle standing still shuts 84 of it
GOAL_TOP: float = (ARENA_HEIGHT - GOAL_WIDTH) / 2  # each goal's mouth is centred on its short wall
GOAL_PAUSE: float = 1.0  # seconds the world stands still after a goal, for both players to see it
SERVE_INSET: float = 200.0  # from the server's back wall to the served puck, 100 ahead of its paddle
SERVE_SPOT_TOLERANCE: float = 0.01  # world units, defensive: today's spots are exact in the network's 32 bits, another may not be
DEAD_PUCK_SPEED: float = 5.0  # world units per second; slower than this, the puck has stopped
DEAD_PUCK_SECONDS: float = 3.0  # how long a stopped puck waits for a paddle before it is served again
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
    """Static rectangles just outside the arena, overlapping at the corners: one along each long
    side, and two on each short side, with the goal's mouth open between them. Nothing closes a
    goal behind its mouth: a puck wholly past the line is a goal at once (`goal_holding_puck`)."""
    half = WALL_THICKNESS / 2
    across = _rectangle(ARENA_WIDTH + 2 * WALL_THICKNESS, WALL_THICKNESS)
    beside_goal = _rectangle(WALL_THICKNESS, GOAL_TOP + WALL_THICKNESS)  # from past the corner to the mouth
    above_goal = (GOAL_TOP - WALL_THICKNESS) / 2  # where the piece above a mouth is centred
    return (
        (across, ARENA_WIDTH / 2, -half),
        (across, ARENA_WIDTH / 2, ARENA_HEIGHT + half),
        (beside_goal, -half, above_goal),
        (beside_goal, -half, ARENA_HEIGHT - above_goal),
        (beside_goal, ARENA_WIDTH + half, above_goal),
        (beside_goal, ARENA_WIDTH + half, ARENA_HEIGHT - above_goal),
    )


WALLS: tuple[Wall, ...] = _walls()  # for the physics and the debug view


def goal_holding_puck(puck_x: float) -> int | None:
    """The seat whose goal the whole puck is in, or None while any of it is still on the ice: the
    left goal is seat 0's, the right one seat 1's. The walls leave only the mouths open, so a puck
    this far out went in through one. A discrete test on the position after the physics step (P6),
    with no time of impact: past the line the only faces are the posts' inner sides, which run
    along x and cannot send the puck back, so a puck that crossed the line during a step is still
    across at its end. The renderer asks too, to show the goal."""
    if puck_x < -PUCK_RADIUS:
        return 0
    if puck_x > ARENA_WIDTH + PUCK_RADIUS:
        return 1
    return None


def _from_back_wall(seat: int, distance: float) -> float:
    """The x `distance` in front of `seat`'s goal line: seat 0 defends the left wall, seat 1 the right."""
    return distance if seat == 0 else ARENA_WIDTH - distance


def serve_spot(seat: int) -> tuple[float, float]:
    """Where `seat` serves from: SERVE_INSET in front of its goal line, at mid height, in front of
    its paddle."""
    return _from_back_wall(seat, SERVE_INSET), ARENA_HEIGHT / 2


def waiting_server(puck: PuckState) -> int | None:
    """The seat whose serve the puck waits for: the puck at rest on that seat's serve spot, where
    only a serve puts it and only a hit takes it from. None while it moves or rests elsewhere. A
    test on the state alone, as `goal_holding_puck`, and not on the SERVE bit, which only the
    serve's tick carries: the guest may lose that state by UDP (ADR 0027), but each state after it
    still shows the puck waiting. The renderer draws the serve's ring from it, and the hockey's
    sounds play the serve on the first state it holds (ADR 0056)."""
    if puck.vx != 0.0 or puck.vy != 0.0:  # a serve leaves the puck at exactly 0, and friction stops it at exactly 0
        return None
    for seat in range(PLAYERS):
        x, y = serve_spot(seat)
        if abs(puck.x - x) <= SERVE_SPOT_TOLERANCE and abs(puck.y - y) <= SERVE_SPOT_TOLERANCE:
            return seat
    return None


def _ticks(seconds: float, dt: float) -> int:
    """Whole ticks of `dt` in `seconds`, at least one. The pause and the stopped puck count ticks
    instead of adding up dt: the game loop's dt is 1/60 s in whole nanoseconds, a hair short, and
    sixty of them added up fall short of a second, so a pause would last a tick longer."""
    return max(1, round(seconds / dt))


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

    def reset(self, x: float, y: float) -> None:
        """Put the paddle back as a match starts it, at a serve: at rest at (x, y) and at its
        normal speed, so a power-up's boost or freeze does not carry over from one goal to the next."""
        body = self.body
        body.x, body.y, body.vx, body.vy = x, y, 0.0, 0.0
        self._speed_scale, self._boost_left = 1.0, 0.0

    def snapshot(self) -> PaddleState:
        body = self.body
        return PaddleState(body.x, body.y)


def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    """The velocity on one axis, cut so that this step ends at the edge at most. The physics moves
    a body before it undoes overlaps, so a paddle let past the edge would sink into the wall, be
    pushed back out, and shake against it."""
    return min(max(velocity, (low - position) / dt), (high - position) / dt)


class HockeySimulation(Minigame[HockeyState, HockeyEvent]):
    """The hockey minigame. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass
    Sandbox, P4 pp.28-29), and reach the physics world, the events and the score only through the
    base's operations; the bodies are the hockey's own. The paddles move, and the puck slides and
    bounces off them, the walls and the obstacles from obstacles.json. A puck wholly in a goal
    scores; the world then stands still for a moment, and the seat that conceded serves."""

    __slots__ = (
        "_puck", "_paddles", "_powerups", "_powerup", "_powerup_wait", "_next_spot", "_next_kind", "_hitter",
        "_server", "_serve_wait", "_still_ticks",
    )

    def __init__(self, powerups: PowerUpSchedule = POWERUPS) -> None:
        super().__init__(HockeyEvent(0), GOALS_TO_WIN)
        half = ARENA_WIDTH / 2
        self._puck: Body = new_puck(half, ARENA_HEIGHT / 2)  # the opening: on the centre line, for both
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(_from_back_wall(0, PADDLE_START_INSET), 0.0, half),
            Paddle(_from_back_wall(1, PADDLE_START_INSET), half, ARENA_WIDTH),
        )
        self._powerups: PowerUpSchedule = powerups
        self._powerup: PowerUpState = NO_POWERUP_STATE
        self._powerup_wait: float = powerups.every_seconds
        self._next_spot: int = 0
        self._next_kind: int = 0
        self._hitter: int | None = None  # the seat whose paddle last hit the puck
        self._server: int = 0  # the seat that serves when the pause after a goal ends
        self._serve_wait: int = 0  # ticks left of that pause; 0 while the puck is in play
        self._still_ticks: int = 0  # ticks the puck has been slower than DEAD_PUCK_SPEED
        self._add_body(self._puck)
        for paddle in self._paddles:
            self._add_body(paddle.body)
        add_arena(self._add_body)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of hockey. While the puck is in play: the paddles follow their intents, the
        physics moves everything, the paddles go back inside their halves, a puck wholly in a goal
        scores, the power-up appears or is taken, and a puck that has stopped is served again.
        After a goal the world stands still for GOAL_PAUSE, with the puck in the goal and the
        intents ignored, and then the seat that conceded serves."""
        if self._serve_wait > 0:
            self._serve_wait -= 1
            if self._serve_wait == 0:
                self._serve(self._server)
            return
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._emit(self._puck_hits(self._step_physics(dt)))
        for paddle in self._paddles:
            paddle.confine()
        if self._score_goal(dt):
            return
        self._emit(self._update_powerup(dt))
        self._serve_stopped_puck(dt)

    def _score_goal(self, dt: float) -> bool:
        """A puck wholly in a goal (`goal_holding_puck`) is a point to the other seat, whoever hit
        it last, and the net stops it. Unless that point won the match, the world then waits
        GOAL_PAUSE before the seat that conceded serves; after the winning goal the base no longer
        calls `_play`, so the puck stays in the goal. Returns whether there was a goal."""
        conceded = goal_holding_puck(self._puck.x)
        if conceded is None:
            return False
        self._puck.vx = self._puck.vy = 0.0
        self._award_point(PLAYERS - 1 - conceded)
        self._emit(HockeyEvent.GOAL)
        if self._outcome is Outcome.PLAYING:
            self._server = conceded
            self._serve_wait = _ticks(GOAL_PAUSE, dt)
        return True

    def _serve_stopped_puck(self, dt: float) -> None:
        """A puck slower than DEAD_PUCK_SPEED for DEAD_PUCK_SECONDS has stopped, perhaps where no
        paddle reaches it: the paddles keep to their halves, and the obstacles stand on the centre
        line. It is served again at once, to the seat whose half it is in; on the centre line,
        where the opening puck sits, it counts as the right seat's. A puck that moves again starts
        the count from zero."""
        puck = self._puck
        if math.hypot(puck.vx, puck.vy) >= DEAD_PUCK_SPEED:
            self._still_ticks = 0
            return
        self._still_ticks += 1
        if self._still_ticks >= _ticks(DEAD_PUCK_SECONDS, dt):
            self._serve(0 if puck.x < ARENA_WIDTH / 2 else 1)

    def _serve(self, seat: int) -> None:
        """Start again from a set picture: both paddles at rest where the match began and at their
        normal speed, and the puck at rest in `seat`'s half, SERVE_INSET from its goal line and in
        front of its paddle. Nobody has hit it yet, so no power-up is taken before the next hit, as
        at the opening. The bodies jump there in one tick, and the SERVE event tells the renderer
        not to slide them."""
        for side, paddle in enumerate(self._paddles):
            paddle.reset(_from_back_wall(side, PADDLE_START_INSET), ARENA_HEIGHT / 2)
        puck = self._puck
        (puck.x, puck.y), puck.vx, puck.vy = serve_spot(seat), 0.0, 0.0
        self._hitter = None
        self._serve_wait = 0
        self._still_ticks = 0
        self._emit(HockeyEvent.SERVE)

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
