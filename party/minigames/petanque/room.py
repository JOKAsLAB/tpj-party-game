"""The petanque between two PCs, on the guest's side: its throws go by TCP, whole."""

from collections.abc import Callable

from party.core.commands import Command, Release
from party.core.controller import Controller
from party.minigames.petanque.state import PetanqueState, Phase


class ThrowSender:
    """Controller (Command, P4 pp.3-7) that wraps the guest's keyboard in a petanque room. Every
    command goes on by UDP, as in the other minigames, so the host shows the guest turning and
    charging. When the player lets go on its turn, it also sends the throw by TCP (`send`, the
    lobby's), with the aim and the charge of the state it was drawing: what the player saw is what
    is thrown, and the throw arrives once and whole (P8 pp.14-17; ADR 0054). One throw a turn: a
    second release before the drawn state shows the ball going is not sent."""

    __slots__ = ("_keyboard", "_send", "_seat", "_sent")

    def __init__(
        self, keyboard: Controller[PetanqueState], send: Callable[[float, float], None], seat: int
    ) -> None:
        self._keyboard: Controller[PetanqueState] = keyboard
        self._send: Callable[[float, float], None] = send
        self._seat: int = seat
        self._sent: bool = False  # this turn's throw went

    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        """The keyboard's commands for `tick`, unchanged; and the throw, if one of them lets go."""
        commands = self._keyboard.poll(tick, state)
        if state.phase is not Phase.AIMING or state.thrower != self._seat:
            self._sent = False
        elif not self._sent and any(isinstance(command, Release) for command in commands):
            self._send(state.aim, state.charge)
            self._sent = True
        return commands
