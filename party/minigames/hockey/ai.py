"""The hockey AI as a controller: for now it guards its goal, following the puck's height."""

from party.core.commands import AXIS_MAX, AXIS_MIN, Command, Move
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PLAYERS,
)
from party.minigames.hockey.state import HockeyState

EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it


class HockeyAI:
    """Controller (Command, P4 pp.3-7) for a hockey seat the computer plays. It reads only the
    HockeyState, the same the screen shows (ADR 0008), and gives the same commands as the keyboard,
    so the minigame cannot tell them apart. For now it only guards: it holds the spot where its
    paddle starts and follows the puck's height. The FSM with Defend, Attack and Recover (P5, P10)
    grows from this guard."""

    __slots__ = ("_seat", "_guard_x", "_commands", "_move_x", "_move_y")

    def __init__(self, seat: int) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        self._seat: int = seat
        self._guard_x: float = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        """A Move towards the guard spot when the stick has to change, else nothing. The list is
        reused on the next poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        paddle = state.paddles[self._seat]
        guard_y = min(max(state.puck.y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)
        move_x = _stick(self._guard_x - paddle.x)
        move_y = _stick(guard_y - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands


def _stick(distance: float) -> float:
    """How far to push the stick to cover `distance` on one axis, a proportional controller (not
    in the slides): all the way when far, less and less on the way in, so the paddle slows down
    and stops on its spot instead of shaking around it."""
    if abs(distance) < ARRIVED_DISTANCE:
        return 0.0
    return min(max(distance / EASE_DISTANCE, AXIS_MIN), AXIS_MAX)
