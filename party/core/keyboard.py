"""The keyboard as a controller: the keys this player holds become commands."""

from collections.abc import Callable
from dataclasses import astuple, dataclass
from typing import Any

import pygame

from party.core.commands import Aim, Charge, Command, Move, Neutral, Release, Undo
from party.core.state import State

BACK_KEY: int = pygame.K_ESCAPE  # kept by the screens: it goes back, and in a match it pauses; never an action's
DEBUG_KEY: int = pygame.K_F3  # kept by the game: app.py switches the debug drawing with it, on any screen
RESERVED_KEYS: tuple[int, ...] = (BACK_KEY, DEBUG_KEY)


@dataclass(frozen=True, slots=True)
class KeyBindings:
    """Which key does each action, as pygame key codes. It is data: remapping the keys makes a new
    KeyBindings and changes no code."""

    up: int = pygame.K_w
    down: int = pygame.K_s
    left: int = pygame.K_a
    right: int = pygame.K_d
    turn_left: int = pygame.K_q  # anticlockwise on screen
    turn_right: int = pygame.K_e  # clockwise on screen
    charge: int = pygame.K_SPACE
    undo: int = pygame.K_u

    def __post_init__(self) -> None:
        keys = astuple(self)
        if len(set(keys)) != len(keys):
            raise ValueError(f"each action needs its own key, got {keys}")
        if any(key in RESERVED_KEYS for key in keys):
            raise ValueError(f"keys {RESERVED_KEYS} are kept by the game, so no action may take them")


DEFAULT_BINDINGS: KeyBindings = KeyBindings()

TickCommand = Callable[[int], Command]  # a command made from the tick alone: Charge, Release, Neutral, Undo


class KeyboardController:
    """Controller (Command, P4 pp.3-7) for the player at this PC's keyboard. The window hands it
    each press and release as it comes, between ticks; they wait in a queue (Event Queue, P4
    pp.34-35) until the next poll turns them into commands for that tick, in the order they came,
    so a tap shorter than a frame still gives a Charge and a Release. Move and Aim go out only
    when the held keys change them, because the intent keeps the last ones; they come from what
    is held when the tick runs, so a tap on a movement key between two ticks moves nothing.

    With `tap_to_charge`, for whoever cannot hold a key down (#80), one tap on the charge key
    starts the charge and the next shoots; letting the key up does nothing. The commands are the
    same Charge and Release, so the minigames, the AI and the network do not change."""

    __slots__ = (
        "_bindings", "_tap_to_charge", "_charging", "_keys", "_held", "_queue", "_commands", "_move_x", "_move_y",
        "_turn",
    )

    def __init__(self, bindings: KeyBindings = DEFAULT_BINDINGS, tap_to_charge: bool = False) -> None:
        self._bindings: KeyBindings = bindings
        self._tap_to_charge: bool = tap_to_charge
        self._charging: bool = False  # with tap_to_charge: a tap started a charge the next tap shoots
        self._keys: frozenset[int] = frozenset(astuple(bindings))
        self._held: set[int] = set()
        self._queue: list[TickCommand] = []
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: int = 0  # the axes last sent, which the intent still holds: -1, 0 or 1
        self._move_y: int = 0
        self._turn: int = 0

    def press(self, key: int) -> None:
        """A key went down. Keys this player does not use, and repeats of a held key, do nothing."""
        if key not in self._keys or key in self._held:
            return
        self._held.add(key)
        if key == self._bindings.undo:
            self._queue.append(Undo)
            return
        if key != self._bindings.charge:
            return
        self._queue.append(Release if self._charging else Charge)
        self._charging = self._tap_to_charge and not self._charging  # always False when the key is held

    def release(self, key: int) -> None:
        """A key went up. A key not seen going down (pressed before the window had focus) does
        nothing, so it cannot shoot a charge that never started."""
        if key not in self._held:
            return
        self._held.remove(key)
        if key == self._bindings.charge and not self._tap_to_charge:
            self._queue.append(Release)

    def let_go(self) -> None:
        """Forget every key and queue a Neutral, whenever the match screen is left: for the pause,
        which a focus loss also opens, for the room's menu, at the end of a match and on the way
        out. The releases that happen away from it never reach the keyboard, whether in another
        window (ADR 0009) or on a menu. Whatever was queued is dropped, since the Neutral would
        undo it in the same tick."""
        self._held.clear()
        self._queue.clear()
        self._queue.append(Neutral)
        self._charging = False
        self._move_x = self._move_y = self._turn = 0

    def hold_pressed(self, is_down: Callable[[int], bool]) -> None:
        """Count as held the movement and turning keys that `is_down` says are down, as play
        starts or comes back from the pause (ADR 0024): whoever holds a direction then expects to
        move at once. The charge and undo keys stay out, so coming back never starts a charge nor
        takes a move back; their release then does nothing, as for any key not seen going down."""
        once = (self._bindings.charge, self._bindings.undo)
        self._held.update(key for key in self._keys if key not in once and is_down(key))

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        """The queued commands for `tick`, oldest first, then Move and Aim if the held keys changed
        them. The keyboard does not read the state. The list is reused on the next poll: copy it
        to keep it."""
        commands = self._commands
        commands.clear()
        for make in self._queue:
            commands.append(make(tick))
        self._queue.clear()
        bindings = self._bindings
        move_x = self._axis(bindings.left, bindings.right)
        move_y = self._axis(bindings.up, bindings.down)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, float(move_x), float(move_y)))
        turn = self._axis(bindings.turn_left, bindings.turn_right)
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, float(turn)))
        return commands

    def _axis(self, negative: int, positive: int) -> int:
        """-1, 0 or 1 from two opposite keys; holding both cancels out. CPython keeps these small
        ints ready-made, so a tick in which no key changes makes no objects."""
        return (positive in self._held) - (negative in self._held)
