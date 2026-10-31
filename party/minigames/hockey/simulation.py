"""Hockey rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Sequence

from party.core.commands import PlayerIntent
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from party.physics.body import Body, Circle, Polygon
from party.physics.world import PhysicsWorld

ARENA_WIDTH: float = 800.0  # world units; the left half is the first player's, the right the second's
ARENA_HEIGHT: float = 600.0
PUCK_RADIUS: float = 12.0
PADDLE_LENGTH: float = 80.0
PADDLE_THICKNESS: float = 16.0
PADDLE_REACH: float = math.hypot(PADDLE_LENGTH / 2, PADDLE_THICKNESS / 2)  # farthest corner, at any angle
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_TURN_SPEED: float = math.pi  # radians per second at full turn: half a turn
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
PLAYERS: int = 2

_HALF_THICKNESS: float = PADDLE_THICKNESS / 2
_HALF_LENGTH: float = PADDLE_LENGTH / 2
PADDLE_SHAPE: Polygon = Polygon((  # a rectangle standing up, centred on the body; shared by both
    (-_HALF_THICKNESS, -_HALF_LENGTH), (_HALF_THICKNESS, -_HALF_LENGTH),
    (_HALF_THICKNESS, _HALF_LENGTH), (-_HALF_THICKNESS, _HALF_LENGTH),
))


class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2)
        self._min_x: float = min_x + PADDLE_REACH
        self._max_x: float = max_x - PADDLE_REACH
        self._min_y: float = PADDLE_REACH
        self._max_y: float = ARENA_HEIGHT - PADDLE_REACH

    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PADDLE_SPEED / stick if stick > 1.0 else PADDLE_SPEED  # a diagonal is no faster
        body.vx = intent.move_x * speed
        body.vy = intent.move_y * speed
        body.angle = math.remainder(body.angle + intent.turn * PADDLE_TURN_SPEED * dt, math.tau)

    def confine(self) -> None:
        """Keep the paddle in its own half, whatever its angle; against an edge it stops."""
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


class HockeySimulation:
    """The hockey minigame as the game loop sees it (`Simulation[HockeyState]`). For now the
    paddles move and the puck waits in the centre; collisions come with the physics task."""

    __slots__ = ("_world", "_puck", "_paddles", "_score")

    def __init__(self) -> None:
        half = ARENA_WIDTH / 2
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = Body(Circle(PUCK_RADIUS), half, ARENA_HEIGHT / 2)
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._score: tuple[int, int] = (0, 0)
        self._world.add(self._puck)
        for paddle in self._paddles:
            self._world.add(paddle.body)

    def initial_state(self) -> HockeyState:
        return self._snapshot(0, HockeyEvent(0))

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        if len(intents) != PLAYERS:
            raise ValueError(f"hockey takes {PLAYERS} intents, got {len(intents)}")
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._world.step(dt)
        for paddle in self._paddles:
            paddle.confine()
        return self._snapshot(tick, HockeyEvent(0))

    def _snapshot(self, tick: int, events: HockeyEvent) -> HockeyState:
        puck = self._puck
        left, right = self._paddles
        return HockeyState(
            tick,
            events,
            PuckState(puck.x, puck.y, puck.vx, puck.vy),
            (left.snapshot(), right.snapshot()),
            self._score,
        )
