"""The hockey AI as a controller: a finite state machine that defends, attacks and recovers."""

import math
from collections.abc import Iterable, Iterator
from enum import Enum

from party.core.commands import AXIS_MAX, AXIS_MIN, Command, Move
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_RADIUS,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    add_arena,
    new_puck,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from party.physics.body import Body
from party.physics.world import PhysicsWorld

EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it
COMING_SPEED: float = 150.0  # world units per second towards the AI's goal: a shot to defend against
AWAY_SPEED: float = 100.0  # world units per second away from it: the puck has gone, back to the spot
HOME_RADIUS: float = 20.0  # world units from the guard spot that count as being home
STRIKE_THROUGH: float = 40.0  # how far past the puck an attack aims, so the paddle arrives at speed
LINE_UP_GAP: float = 10.0  # world units left between paddle and puck while lining up, so it does not touch
GET_BEHIND: float = PUCK_RADIUS + PADDLE_RADIUS + LINE_UP_GAP  # centre to centre, behind the puck
LOOK_AHEAD_SECONDS: float = 1.5  # how far ahead the AI runs the physics to see where a shot goes
LOOK_AHEAD_STEPS: int = round(LOOK_AHEAD_SECONDS * TICK_RATE)
STEP: float = 1 / TICK_RATE  # the match's own step, so the look ahead moves like the real puck
TRAJECTORY_EVENTS: HockeyEvent = (  # after any of these the puck goes another way: look again
    HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN
)


class Mode(Enum):
    """The states of the FSM (P5 p.2): one named mode of behaviour at a time."""

    DEFEND = "defend"
    ATTACK = "attack"
    RECOVER = "recover"


class Cue(Enum):
    """The events of the FSM (P5 p.2), read from each snapshot."""

    PUCK_COMING = "puck coming"
    PUCK_AWAY = "puck away"
    PUCK_IN_REACH = "puck in reach"
    AT_HOME = "at home"


TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {  # the transition function, as a table (P5 p.17)
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,  # a self-loop (P5 p.8): a shot outranks the rest
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}


def next_mode(mode: Mode, cues: Iterable[Cue]) -> Mode:
    """The transition function δ (P5 pp.7, 17): the first cue, in priority order, that has a rule
    for this mode picks the next one; with none, the mode stays. One decision per tick (P5 p.26)."""
    for cue in cues:
        target = TRANSITIONS.get((mode, cue))
        if target is not None:
            return target
    return mode


class LookAhead:
    """The AI's look ahead (an NPC that predicts, P10): the puck alone in the arena, run forward
    with the match's own physics and step, until it crosses the guard line. Built once; each look
    ahead only puts the one puck where the snapshot says."""

    __slots__ = ("_world", "_puck")

    def __init__(self) -> None:
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = new_puck(0.0, 0.0)
        self._world.add(self._puck)
        add_arena(self._world.add)

    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        """The height at which the puck crosses x = `line_x` going the `toward` way, bounces and
        friction included; None if it does not get there in LOOK_AHEAD_SECONDS. The paddles are
        left out: where they will be is what the AI is deciding."""
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
        for _ in range(LOOK_AHEAD_STEPS):
            self._world.step(STEP)
            if (body.x - line_x) * toward >= 0:
                return body.y
        return None


class HockeyAI:
    """Controller (Command, P4 pp.3-7) for a hockey seat the computer plays, an NPC (P10 pp.4-5)
    run by a finite state machine (P5). It reads only the HockeyState, the same the screen shows
    (ADR 0008), and gives the same commands as the keyboard. Each mode has its own aim, its Moore
    output (P5 p.14): Defend waits where the puck will cross the guard line, Attack drives through
    the puck towards the rival's goal, Recover goes back to the guard spot. The commands are Mealy
    outputs: they depend on the mode and on where the paddle is, and go out only when they change."""

    __slots__ = (
        "_seat", "_home", "_toward_goal", "_rival_goal", "_mode", "_target",
        "_look_ahead", "_crossing", "_looked", "_commands", "_move_x", "_move_y",
    )

    def __init__(self, seat: int, look_ahead: LookAhead | None = None) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        guard_x = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._seat: int = seat
        self._home: tuple[float, float] = (guard_x, ARENA_HEIGHT / 2)
        self._toward_goal: float = -1.0 if seat == 0 else 1.0  # the sign of x towards this seat's goal
        self._rival_goal: tuple[float, float] = (ARENA_WIDTH if seat == 0 else 0.0, ARENA_HEIGHT / 2)
        self._mode: Mode = Mode.DEFEND
        self._target: tuple[float, float] = self._home
        self._look_ahead: LookAhead = look_ahead or LookAhead()  # a test may pass one that counts
        self._crossing: float | None = None  # where the current shot crosses the guard line, if it does
        self._looked: bool = False  # whether _crossing already answers for this shot, even with None
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0

    @property
    def mode(self) -> Mode:
        return self._mode

    @property
    def target(self) -> tuple[float, float]:
        """Where the current mode wants the paddle: the Moore output of the last poll."""
        return self._target

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        """One tick of the FSM (P5 p.23): the cues pick a transition, then the mode aims the paddle.
        A Move goes out when the stick has to change, else nothing. The list is reused on the next
        poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        mode = next_mode(self._mode, self._cues(state))
        if mode is not self._mode or state.events & TRAJECTORY_EVENTS:
            self._looked = False
        self._mode = mode
        self._target = self._aim(state)
        paddle = state.paddles[self._seat]
        move_x = _stick(self._target[0] - paddle.x)
        move_y = _stick(self._target[1] - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands

    def _cues(self, state: HockeyState) -> Iterator[Cue]:
        """The events that hold this tick, in priority order (P5 p.26): a shot at the goal first,
        then the puck going away, then the puck within reach, then being home."""
        puck, paddle = state.puck, state.paddles[self._seat]
        approach = puck.vx * self._toward_goal  # above 0 when the puck comes at this seat's goal
        in_my_half = (puck.x - ARENA_WIDTH / 2) * self._toward_goal > 0
        if approach > COMING_SPEED:
            yield Cue.PUCK_COMING
        if not in_my_half or approach < -AWAY_SPEED:
            yield Cue.PUCK_AWAY
        if in_my_half:
            yield Cue.PUCK_IN_REACH
        if math.hypot(paddle.x - self._home[0], paddle.y - self._home[1]) < HOME_RADIUS:
            yield Cue.AT_HOME

    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The Moore output (P5 p.14): each mode's own aim, worked out from the snapshot."""
        match self._mode:
            case Mode.DEFEND:
                return self._home[0], self._guard_y(state.puck)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home

    def _guard_y(self, puck: PuckState) -> float:
        """Where to wait on the guard line: where a shot will cross it, seen by running the physics
        ahead once per shot; with no shot coming, level with the puck."""
        y = puck.y
        if puck.vx * self._toward_goal > 0:
            if not self._looked:
                self._crossing = self._look_ahead.crossing_y(puck, self._home[0], self._toward_goal)
                self._looked = True
            if self._crossing is not None:
                y = self._crossing
        return min(max(y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)

    def _strike_point(self, state: HockeyState) -> tuple[float, float]:
        """Line up behind the puck, as seen from the rival's goal, then drive through it, so the hit
        sends it towards that goal."""
        puck, paddle = state.puck, state.paddles[self._seat]
        dx, dy = puck.x - self._rival_goal[0], puck.y - self._rival_goal[1]
        length = math.hypot(dx, dy)  # never 0: a puck in this half is far from the rival's goal
        ux, uy = dx / length, dy / length  # from the rival's goal through the puck, towards this side
        behind = (paddle.x - puck.x) * ux + (paddle.y - puck.y) * uy > 0
        reach = -STRIKE_THROUGH if behind else GET_BEHIND
        return puck.x + ux * reach, puck.y + uy * reach


def _stick(distance: float) -> float:
    """How far to push the stick to cover `distance` on one axis, a proportional controller (not
    in the slides): all the way when far, less and less on the way in, so the paddle slows down
    and stops on its spot instead of shaking around it."""
    if abs(distance) < ARRIVED_DISTANCE:
        return 0.0
    return min(max(distance / EASE_DISTANCE, AXIS_MIN), AXIS_MAX)
