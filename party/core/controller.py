"""Where a player's commands come from."""

from typing import Protocol

from party.core.commands import Command
from party.core.state import State


class Controller(Protocol):
    """Keyboard, AI or network (Command, P4): the minigame asks each one the same way."""

    def poll(self, tick: int, state: State) -> list[Command]:
        """Commands for `tick`, given the last state this player has seen. The minigame makes
        the tick-0 state before the first poll, so there is always one."""
        ...
