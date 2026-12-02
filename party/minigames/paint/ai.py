"""The computer's player in the Pinta: it goes for the nearest floor that is not its colour, and
walks round the blocks by A*."""

import math

from party.core.commands import Aim, Charge, Command, Move, Release
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.minigames.paint.arena import OPEN_SEED, Arena, generate_arena
from party.minigames.paint.pathfinding import find_path, path_cost
from party.minigames.paint.player import SHOT_COOLDOWN
from party.minigames.paint.simulation import CELL_SIZE, MAX_RANGE, MIN_RANGE, cell_at
from party.minigames.paint.state import COLUMNS, PaintState, PickupState, PlayerState, paint_of

RETARGET_TICKS: int = TICK_RATE // 2  # how often the AI looks for a new target: the floor changes slowly
AIM_TOLERANCE: float = 0.08  # radians off the target that still count as aimed; a tick turns 0.05
WAIT_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)  # after a shot, the AI waits as the simulation does
ARRIVE: float = CELL_SIZE  # world units from a cell's centre that count as there: a block may keep the player off it


def nearest_to_paint(floor: bytes, blocked: bytes, own: int, x: float, y: float) -> tuple[float, float] | None:
    """The centre of the nearest cell that is not painted `own` and not under a block (`blocked`, a
    byte per cell), at least MIN_RANGE from (x, y), or None if there is none: a cell closer than
    MIN_RANGE is under the player's feet, where no shot lands. It looks at every cell, in a straight
    line: walking there is the A*'s job, but a shot flies over the blocks."""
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


def _cell_centre(cell: int) -> tuple[float, float]:
    return (cell % COLUMNS + 0.5) * CELL_SIZE, (cell // COLUMNS + 0.5) * CELL_SIZE


class AIPaths:
    """The cells each AI seat plans to walk through, for the debug view to draw (ADR 0047). The AI
    writes its seat's list and the renderer only reads it: the path is the AI's, not the
    simulation's, so it never goes in the state. An empty list is no path."""

    __slots__ = ("cells",)

    def __init__(self) -> None:
        self.cells: list[list[int]] = [[] for _ in range(PLAYERS)]


class PaintAI:
    """Controller (Command, P4 pp.3-7) for a Pinta seat the computer plays, an NPC (P10 pp.4-5)
    that finds its way by A* (P10 p.13). It reads only the PaintState, the same the screen shows
    (ADR 0008), and gives the same commands as the keyboard; it knows the arena's blocks from the
    state's seed. Every RETARGET_TICKS, or once its goal is gone, it chooses: a pick-up on the floor
    it reaches before the other player, by the cost of the two paths, or else the nearest cell to
    paint (`nearest_to_paint`). It walks the path cell by cell, to the pick-up or until the cell to
    paint is in range; then it turns until it aims there and holds the charge until the state shows
    the charge that lands there, as `shot_range` says, and lets go. The shot flies over the blocks,
    so only walking needs the path. The commands go out only when they change."""

    __slots__ = (
        "_seat", "_own", "_target", "_next_look", "_charging", "_next_charge", "_commands", "_move", "_turn",
        "_arena", "_path", "_pickup_at", "_paths",
    )

    def __init__(self, seat: int, paths: AIPaths | None = None) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        self._seat: int = seat
        self._own: int = paint_of(seat)
        self._target: tuple[float, float] | None = None  # the cell to paint, while not going for a pick-up
        self._next_look: int = 0  # the tick from which the AI chooses again
        self._charging: bool = False
        self._next_charge: int = 0  # the tick from which it may charge again, after the cooldown
        self._commands: list[Command] = []  # reused by every poll
        self._move: tuple[float, float] = (0.0, 0.0)  # the last Move and Aim sent, which the intent keeps
        self._turn: float = 0.0
        self._arena: Arena = generate_arena(OPEN_SEED)  # made again from the state's seed when it changes
        self._path: list[int] = []  # the cells still to walk through, the next first
        self._pickup_at: tuple[float, float] | None = None  # the pick-up the path goes to, if it goes to one
        self._paths: AIPaths = AIPaths() if paths is None else paths

    def poll(self, tick: int, state: PaintState) -> list[Command]:
        """The commands for `tick`. The list is reused on the next poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        me = state.players[self._seat]
        if self._goal_gone(tick, state):
            self._choose(tick, state, me)
        move = self._follow(me)
        target = None if self._pickup_at is not None else self._target
        turn, ready, needed = 0.0, False, 0.0
        if target is not None:
            dx, dy = target[0] - me.x, target[1] - me.y
            distance = math.hypot(dx, dy)
            if distance <= MAX_RANGE:
                move = (0.0, 0.0)
                self._path.clear()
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

    def _goal_gone(self, tick: int, state: PaintState) -> bool:
        """Time to choose again: the RETARGET_TICKS are up, the pick-up it went for is gone, or the
        cell it meant to paint is already its colour, or it had no goal."""
        if tick >= self._next_look:
            return True
        if self._pickup_at is not None:
            return state.pickup is None
        target = self._target
        return target is None or state.floor[cell_at(*target)] == self._own

    def _choose(self, tick: int, state: PaintState, me: PlayerState) -> None:
        """A pick-up it gets to first, or else the nearest cell to paint, walking by A* only if that
        cell is out of range. The plan goes to the AIPaths, for the debug view."""
        if state.seed != self._arena.seed:
            self._arena = generate_arena(state.seed)
        blocked = self._arena.blocked
        here = cell_at(me.x, me.y)
        self._next_look = tick + RETARGET_TICKS
        pickup = state.pickup
        path = self._pickup_path(pickup, state.players[1 - self._seat], here)
        self._pickup_at = None if path is None or pickup is None else (pickup.x, pickup.y)
        if path is None:
            self._target = target = nearest_to_paint(state.floor, blocked, self._own, me.x, me.y)
            far = target is not None and math.hypot(target[0] - me.x, target[1] - me.y) > MAX_RANGE
            path = find_path(blocked, here, cell_at(*target)) if target is not None and far else None
        self._path[:] = [] if path is None else path
        self._paths.cells[self._seat] = self._path

    def _pickup_path(self, pickup: PickupState | None, other: PlayerState, here: int) -> list[int] | None:
        """The path to the pick-up, if there is one and this seat's path costs no more than the other
        player's: a pick-up the other gets to first is not worth the walk."""
        if pickup is None:
            return None
        blocked = self._arena.blocked
        goal = cell_at(pickup.x, pickup.y)
        mine = find_path(blocked, here, goal)
        if mine is None:
            return None
        theirs = find_path(blocked, cell_at(other.x, other.y), goal)
        if theirs is not None and path_cost(theirs) < path_cost(mine):
            return None
        return mine

    def _follow(self, me: PlayerState) -> tuple[float, float]:
        """The stick towards the next cell of the path: cells within ARRIVE of the player are passed.
        With none left, a pick-up's last stretch goes straight to the pick-up itself, which is not at
        a cell's centre and has no block near it (CLEARANCE); with no pick-up, it stands still."""
        path = self._path
        while path:
            x, y = _cell_centre(path[0])
            dx, dy = x - me.x, y - me.y
            distance = math.hypot(dx, dy)
            if distance > ARRIVE:
                return dx / distance, dy / distance
            path.pop(0)
        if self._pickup_at is None:
            return 0.0, 0.0
        dx, dy = self._pickup_at[0] - me.x, self._pickup_at[1] - me.y
        distance = math.hypot(dx, dy)
        return (dx / distance, dy / distance) if distance > 0.0 else (0.0, 0.0)
