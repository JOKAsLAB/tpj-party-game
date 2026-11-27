"""The base of the minigames: what they all share, handed to each one as operations."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from enum import IntFlag
from typing import Any, final

from party.core.commands import PlayerIntent
from party.core.state import SCORE_MAX, WON_BY, Outcome, State
from party.physics.body import Body
from party.physics.world import Contact, PhysicsWorld

PLAYERS: int = 2  # one seat each; a minigame takes one intent per seat, in seat order


class Minigame[S: State[Any], E: IntFlag](ABC):
    """Subclass Sandbox (P4 pp.28-29). Each minigame writes its rules in `_play`, the sandbox
    method, with the operations this base gives it: `_add_body` and `_step_physics` for the
    physics world, `_emit` for the tick's events and `_award_point` for the score. Only the base
    holds the world, the events and the score, so changing one of them changes a method here,
    not every minigame; the bodies stay the minigame's own (ADR 0008).
    To the game loop a minigame is a `Simulation` (Update Method, P4 pp.25-26): `update` runs
    one tick, and stops calling `_play` once a seat has won. The `@final` methods are the
    contract: a minigame calls them and never overrides them."""

    __slots__ = ("_world", "_no_events", "_events", "_score", "_outcome", "_points_to_win")

    def __init__(self, no_events: E, points_to_win: int) -> None:
        if not 0 < points_to_win <= SCORE_MAX:
            raise ValueError(f"points_to_win must be in [1, {SCORE_MAX}], got {points_to_win}")
        self._world: PhysicsWorld = PhysicsWorld()
        self._no_events: E = no_events  # this minigame's empty set of events
        self._events: E = no_events
        self._score: tuple[int, int] = (0, 0)
        self._outcome: Outcome = Outcome.PLAYING
        self._points_to_win: int = points_to_win

    @final
    def initial_state(self) -> S:
        """The tick-0 state, before anything has been played."""
        return self._snapshot(0, self._no_events)

    @final
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """One tick: the minigame plays it, unless the match is already won, and the tick's state
        comes out with the events raised while it was played."""
        if len(intents) != PLAYERS:
            raise ValueError(f"a minigame takes {PLAYERS} intents, got {len(intents)}")
        self._events = self._no_events
        if self._outcome is Outcome.PLAYING:
            self._play(intents, dt)
        return self._snapshot(tick, self._events)

    @abstractmethod
    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """The sandbox method: one tick of this minigame's rules, written with the operations below."""

    @abstractmethod
    def _snapshot(self, tick: int, events: E) -> S:
        """This minigame's state for `tick`, passing on the `_score` and `_outcome` the base keeps."""

    @final
    def _add_body(self, body: Body) -> None:
        """Put a body in the physics world, where `_step_physics` moves it."""
        self._world.add(body)

    @final
    def _step_physics(self, dt: float) -> Sequence[Contact]:
        """Move every body one step and resolve the hits (P6). Returns the step's contacts, in a
        list the next step reuses."""
        return self._world.step(dt)

    @final
    def _emit(self, events: E) -> None:
        """Raise events in this tick's state, for the screen, the sound and the AI to react to."""
        self._events |= events

    @final
    def _award_point(self, seat: int) -> None:
        """One point to `seat`. The first seat to reach `points_to_win` wins, and the match ends
        on that point: any point after it, even in the same tick, is not counted."""
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        if self._outcome is not Outcome.PLAYING:
            return
        first, second = self._score
        self._score = (first + 1, second) if seat == 0 else (first, second + 1)
        if self._score[seat] >= self._points_to_win:
            self._outcome = WON_BY[seat]
