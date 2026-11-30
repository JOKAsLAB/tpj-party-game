"""The computer's player in the petanque: it rolls each ball to stop just short of the jack."""

import math

from party.core.commands import Aim, Charge, Command, Release
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    AIM_SPEED,
    BALL_RADIUS,
    CIRCLE_X,
    CIRCLE_Y,
    FLIGHT_SECONDS,
    GROUND_FRICTION,
    JACK_RADIUS,
    LANDING_KEEP,
    MAX_RANGE,
    MIN_RANGE,
    STRAIGHT,
)
from party.minigames.petanque.state import CHARGE_MAX, CHARGE_MIN, PetanqueState, Phase

THINK_TICKS: int = TICK_RATE // 2  # it waits this long when its turn comes, so the player sees whose turn it is
AIM_TOLERANCE: float = 0.6 * AIM_SPEED / TICK_RATE  # radians: a window 1.2 ticks of turning wide, so a tick never skips it
# World units from the jack's centre to the ball's where the AI wants it to stop: a little before touching the
# jack. The charge goes up a tick at a time, so the ball may roll up to ~7 units further than planned.
SHORT_OF_JACK: float = BALL_RADIUS + JACK_RADIUS + 10.0
# The small mistakes it makes, one per throw, in turn: radians off the aim and world units off the distance.
# A cycle, not chance: the same match plays the same way, so a test can count on it.
MISTAKES: tuple[tuple[float, float], ...] = ((0.0, 0.0), (0.03, -15.0), (-0.02, 20.0), (0.015, 10.0), (-0.03, -10.0))


def charge_for(distance: float) -> float:
    """The charge whose throw stops `distance` from the circle when nothing is in its way: the
    inverse of `stop_distance`. A throw of range r lands with speed k·r, k = LANDING_KEEP /
    FLIGHT_SECONDS, and rolls (k·r)² / 2f further, so it stops at d = r + a·r², a = k² / 2f. The
    quadratic formula gives r = (√(1 + 4·a·d) − 1) / 2a, and the charge is where r sits between
    MIN_RANGE and MAX_RANGE. A distance out of reach gets the nearest charge there is."""
    keep = LANDING_KEEP / FLIGHT_SECONDS
    a = keep * keep / (2.0 * GROUND_FRICTION)
    reach = (math.sqrt(1.0 + 4.0 * a * max(distance, 0.0)) - 1.0) / (2.0 * a)
    charge = (reach - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
    return min(max(charge, CHARGE_MIN), CHARGE_MAX)


def plan_throw(jack_x: float, jack_y: float, mistake: tuple[float, float]) -> tuple[float, float]:
    """The aim and the charge that roll a ball to SHORT_OF_JACK before the jack, along the line
    from the circle, off by `mistake`. The aim stays within AIM_LIMIT of STRAIGHT, as the
    simulation keeps it: a jack beyond that gets the nearest aim there is."""
    dx, dy = jack_x - CIRCLE_X, jack_y - CIRCLE_Y
    aim_error, distance_error = mistake
    aim = min(max(math.atan2(dy, dx) + aim_error, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT)
    return aim, charge_for(math.hypot(dx, dy) - SHORT_OF_JACK + distance_error)


class PetanqueAI:
    """Controller (Command, P4 pp.3-7) for a petanque seat the computer plays, a simple NPC (P10
    pp.4-5) that only points: it rolls each ball to stop just before the jack and never shoots at
    the other balls. It reads only the PetanqueState, the same the screen shows (ADR 0008), and
    gives the same commands as the keyboard. When its turn comes, it plans the throw
    (`plan_throw`) with the next of its MISTAKES, waits THINK_TICKS, turns until it aims there,
    and holds the charge until the state shows the charge it planned, then lets go. The commands
    go out only when they change."""

    __slots__ = ("_seat", "_plan", "_ready_at", "_throws", "_charging", "_turn", "_commands")

    def __init__(self, seat: int) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        self._seat: int = seat
        self._plan: tuple[float, float] | None = None  # this turn's aim and charge; None while it waits for its turn
        self._ready_at: int = 0  # the tick from which it plays this turn
        self._throws: int = 0  # balls it has thrown this match: the next mistake follows it
        self._charging: bool = False
        self._turn: float = 0.0  # the last Aim sent, which the intent keeps
        self._commands: list[Command] = []  # reused by every poll

    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        """The commands for `tick`. The list is reused on the next poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        if state.phase is not Phase.AIMING or state.thrower != self._seat:
            self._plan = None
            return commands
        plan = self._plan
        if plan is None:
            mistake = MISTAKES[self._throws % len(MISTAKES)]
            plan = self._plan = plan_throw(state.jack.x, state.jack.y, mistake)
            self._ready_at = tick + THINK_TICKS
        if tick < self._ready_at:
            return commands
        aim, charge = plan
        error = aim - state.aim  # both within AIM_LIMIT of STRAIGHT: never the long way round
        aimed = abs(error) <= AIM_TOLERANCE
        turn = 0.0 if aimed else math.copysign(1.0, error)
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, turn))
        if self._charging and state.charge >= charge:
            commands.append(Release(tick))
            self._charging = False
            self._throws += 1
        elif not self._charging and aimed:
            commands.append(Charge(tick))
            self._charging = True
        return commands
