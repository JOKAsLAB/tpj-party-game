"""Where a player's commands come from."""

from typing import Any, Protocol

from party.core.commands import Command
from party.core.state import State


class Controller[S: State[Any]](Protocol):
    """Keyboard, AI or network (Command, P4): the minigame asks each one the same way.
    `S` is the minigame's state, so the hockey AI reads a `HockeyState` without a cast."""

    def poll(self, tick: int, state: S) -> list[Command]:
        """Commands for `tick`, given the last state this player has seen. The minigame makes
        the tick-0 state before the first poll, so there is always one."""
        ...
