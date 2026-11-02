"""Hockey rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Sequence

from party.core.commands import PlayerIntent
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from party.physics.body import Body, Circle, Compound, Point, Polygon
from party.physics.concave import make_compound
from party.physics.world import Contact, PhysicsWorld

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
PUCK_MASS: float = 1.0
PADDLE_MASS: float = 10.0  # much heavier than the puck: the puck bounces off it as off a moving wall
PUCK_RESTITUTION: float = 0.9  # a hit keeps 90% of the closing speed; walls and paddles keep it all
PUCK_FRICTION: float = 20.0  # world units per second per second: ice, so a hard hit slides for long
WALL_THICKNESS: float = 100.0  # far more than the puck moves in a tick, so it cannot pass through
L_THICKNESS: float = 20.0  # the L piece: an upright bar with a foot to the right, at the bottom
L_HEIGHT: float = 120.0
L_WIDTH: float = 80.0
L_X: float = ARENA_WIDTH / 2 - L_WIDTH / 2  # top left corner, astride the centre line
L_Y: float = 60.0  # well above the puck's start, so a serve does not hit it
L_OUTLINE: tuple[Point, ...] = (  # body coordinates, from the top left corner
    (0.0, 0.0), (L_THICKNESS, 0.0), (L_THICKNESS, L_HEIGHT - L_THICKNESS),
    (L_WIDTH, L_HEIGHT - L_THICKNESS), (L_WIDTH, L_HEIGHT), (0.0, L_HEIGHT),
)


def _rectangle(width: float, height: float) -> Polygon:
    """A rectangle centred on its body."""
    half_width, half_height = width / 2, height / 2
    return Polygon((
        (-half_width, -half_height), (half_width, -half_height),
        (half_width, half_height), (-half_width, half_height),
    ))


PADDLE_SHAPE: Polygon = _rectangle(PADDLE_THICKNESS, PADDLE_LENGTH)  # standing up; shared by both


StaticPiece = tuple[Polygon | Compound, float, float]  # a shape that never moves, and where its body sits


def _walls() -> tuple[StaticPiece, ...]:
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


L_SHAPE: Compound = make_compound(L_OUTLINE)  # worked out once, when the module loads
STATIC_PIECES: tuple[StaticPiece, ...] = (*_walls(), (L_SHAPE, L_X, L_Y))  # for the physics and the debug view


class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2, mass=PADDLE_MASS)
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
    """The hockey minigame as the game loop sees it (`Simulation[HockeyState]`). The paddles move,
    and the puck slides and bounces off them, the walls and the L; goals and score come with the
    hockey rules."""

    __slots__ = ("_world", "_puck", "_paddles", "_score")

    def __init__(self) -> None:
        half = ARENA_WIDTH / 2
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = Body(
            Circle(PUCK_RADIUS), half, ARENA_HEIGHT / 2,
            mass=PUCK_MASS, restitution=PUCK_RESTITUTION, friction=PUCK_FRICTION,
        )
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._score: tuple[int, int] = (0, 0)
        self._world.add(self._puck)
        for paddle in self._paddles:
            self._world.add(paddle.body)
        for shape, x, y in STATIC_PIECES:
            self._world.add(Body(shape, x, y, is_static=True))

    def initial_state(self) -> HockeyState:
        return self._snapshot(0, HockeyEvent(0))

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        if len(intents) != PLAYERS:
            raise ValueError(f"hockey takes {PLAYERS} intents, got {len(intents)}")
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        events = self._puck_hits(self._world.step(dt))
        for paddle in self._paddles:
            paddle.confine()
        return self._snapshot(tick, events)

    def _puck_hits(self, contacts: Sequence[Contact]) -> HockeyEvent:
        """What the puck hit this tick, from the physics contacts: the static bodies are the walls
        and the L, which count as walls, and the only other moving bodies are paddles."""
        events = HockeyEvent(0)
        puck = self._puck
        for contact in contacts:
            if contact.a is puck or contact.b is puck:
                other = contact.b if contact.a is puck else contact.a
                events |= HockeyEvent.PUCK_HIT_WALL if other.is_static else HockeyEvent.PUCK_HIT_PADDLE
        return events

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
