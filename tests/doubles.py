"""Test doubles shared by more than one test file: stand-ins that take a test, in one tick, to a
moment the real game takes minutes to reach."""

from collections.abc import Sequence
from dataclasses import replace

from party.core.commands import PlayerIntent
from party.core.keyboard import KeyboardController
from party.core.loop import FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState


class WonAtOnce:
    """The hockey, with the left seat the winner from the first tick. It wraps the hockey instead
    of extending it, because the minigames' `update` is final (ADR 0021)."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        return replace(self._hockey.update(tick, intents, dt), outcome=Outcome.SEAT_0_WON)


def won_at_once(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """A match against the AI, made as `party.app` makes one, that the left seat wins on its first
    tick."""
    return GameLoop(WonAtOnce(), (keyboard, HockeyAI(seat=1)), FixedStep())
