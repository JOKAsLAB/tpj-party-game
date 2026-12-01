"""The computer's player in the Pinta: it goes for the nearest floor that is not its colour."""

import math

from party.core.commands import Aim, Charge, Command, Move, Release
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.minigames.paint.arena import OPEN_SEED, Arena, generate_arena
from party.minigames.paint.player import SHOT_COOLDOWN
from party.minigames.paint.simulation import CELL_SIZE, MAX_RANGE, MIN_RANGE, cell_at
from party.minigames.paint.state import COLUMNS, PaintState, paint_of

RETARGET_TICKS: int = TICK_RATE // 2  # how often the AI looks for a new target: the floor changes slowly
AIM_TOLERANCE: float = 0.08  # radians off the target that still count as aimed; a tick turns 0.05
WAIT_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)  # after a shot, the AI waits as the simulation does


def nearest_to_paint(floor: bytes, blocked: bytes, own: int, x: float, y: float) -> tuple[float, float] | None:
    """The centre of the nearest cell that is not painted `own` and not under a block (`blocked`, a
    byte per cell), at least MIN_RANGE from (x, y), or None if there is none: a cell closer than
    MIN_RANGE is under the player's feet, where no shot lands. It looks at every cell, in a straight
    line: going round the blocks by A* is issue #31."""
    best: tuple[float, float] | None = None
    best_squared = math.inf
    reach_squared = MIN_RANGE * MIN_RANGE
    for cell, paint in enumerate(floor):
        if paint == own or blocked[cell]:
            continue
        centre_x = (cell % COLUMNS + 0.5) * CELL_SIZE
        centre_y = (cell // COLUMNS + 0.5) * CELL_SIZE
        squared = (centre_x - x) ** 2 + (centre_y - y) ** 2
        if reach_squared <= squared < best_squared:
            best, best_squared = (centre_x, centre_y), squared
    return best


class PaintAI:
    """Controller (Command, P4 pp.3-7) for a Pinta seat the computer plays, a simple NPC (P10
    pp.4-5). It reads only the PaintState, the same the screen shows (ADR 0008), and gives the same
    commands as the keyboard. It knows the arena's blocks from the state's seed. Every RETARGET_TICKS, or once its target is painted its colour, it
    picks the nearest cell to paint (`nearest_to_paint`). It walks until the target is in range,
    turns until it aims at it, and holds the charge until the state shows the charge that lands
    there, as `shot_range` says, then lets go. The commands go out only when they change."""

    __slots__ = ("_seat", "_own", "_target", "_next_look", "_charging", "_next_charge", "_commands", "_move", "_turn", "_arena")

    def __init__(self, seat: int) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        self._seat: int = seat
        self._own: int = paint_of(seat)
        self._target: tuple[float, float] | None = None
        self._next_look: int = 0  # the tick from which the AI looks for a new target
        self._charging: bool = False
        self._next_charge: int = 0  # the tick from which it may charge again, after the cooldown
        self._commands: list[Command] = []  # reused by every poll
        self._move: tuple[float, float] = (0.0, 0.0)  # the last Move and Aim sent, which the intent keeps
        self._turn: float = 0.0
        self._arena: Arena = generate_arena(OPEN_SEED)  # made again from the state's seed when it changes

    def poll(self, tick: int, state: PaintState) -> list[Command]:
        """The commands for `tick`. The list is reused on the next poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        me = state.players[self._seat]
        target = self._target
        if target is None or tick >= self._next_look or state.floor[cell_at(*target)] == self._own:
            if state.seed != self._arena.seed:
                self._arena = generate_arena(state.seed)
            target = self._target = nearest_to_paint(state.floor, self._arena.blocked, self._own, me.x, me.y)
            self._next_look = tick + RETARGET_TICKS
        move, turn, ready, needed = (0.0, 0.0), 0.0, False, 0.0
        if target is not None:
            dx, dy = target[0] - me.x, target[1] - me.y
            distance = math.hypot(dx, dy)
            if distance > MAX_RANGE:
                move = (dx / distance, dy / distance)
            error = math.remainder(math.atan2(dy, dx) - me.aim, math.tau)
            aimed = abs(error) <= AIM_TOLERANCE
            turn = 0.0 if aimed else math.copysign(1.0, error)
            ready = aimed and MIN_RANGE <= distance <= MAX_RANGE
            needed = (distance - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
        if self._charging and (me.charge >= needed or not ready):
            commands.append(Release(tick))
            self._charging = False
            self._next_charge = tick + WAIT_TICKS
        elif not self._charging and ready and tick >= self._next_charge:
            commands.append(Charge(tick))
            self._charging = True
        if move != self._move:
            self._move = move
            commands.append(Move(tick, *move))
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, turn))
        return commands
