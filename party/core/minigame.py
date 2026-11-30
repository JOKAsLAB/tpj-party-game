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
    method, with the operations this base gives it: `_add_body`, `_remove_body`, `_step_physics`
    and `_landings` for the physics world, `_emit` for the tick's events, and `_award_point` or
    `_set_score` for the score.
    A match ends in one of two ways: on points, when a seat reaches `points_to_win` (the hockey), or
    when the minigame calls `_end_match` (the Pinta, on time; ADR 0037). Only the base holds the
    world, the events, the score and the outcome, so changing one of them changes a method here,
    not every minigame; the bodies stay the minigame's own (ADR 0008).
    To the game loop a minigame is a `Simulation` (Update Method, P4 pp.25-26): `update` runs
    one tick, and stops calling `_play` once the match is over. The `@final` methods are the
    contract: a minigame calls them and never overrides them."""

    __slots__ = ("_world", "_no_events", "_events", "_score", "_outcome", "_points_to_win")

    def __init__(self, no_events: E, points_to_win: int | None = None) -> None:
        """`points_to_win` None: no score wins the match, which goes on until `_end_match`."""
        if points_to_win is not None and not 0 < points_to_win <= SCORE_MAX:
            raise ValueError(f"points_to_win must be in [1, {SCORE_MAX}], got {points_to_win}")
        self._world: PhysicsWorld = PhysicsWorld()
        self._no_events: E = no_events  # this minigame's empty set of events
        self._events: E = no_events
        self._score: tuple[int, int] = (0, 0)
        self._outcome: Outcome = Outcome.PLAYING
        self._points_to_win: int | None = points_to_win

    @final
    def initial_state(self) -> S:
        """The tick-0 state, before anything has been played."""
        return self._snapshot(0, self._no_events)

    @final
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """One tick: the minigame plays it, unless the match is already over, and the tick's
        state comes out with the events raised while it was played."""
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
    def _remove_body(self, body: Body) -> None:
        """Take a body out of the physics world, as the Pinta does with a ball once it has landed."""
        self._world.remove(body)

    @final
    def _step_physics(self, dt: float) -> Sequence[Contact]:
        """Move every body one step and resolve the hits (P6). Returns the step's contacts, in a
        list the next step reuses."""
        return self._world.step(dt)

    @final
    def _landings(self) -> Sequence[Body]:
        """The bodies that reached the ground in the last `_step_physics` (ballistics, ficha; ADR
        0036), in a list the next step reuses. The minigame decides what a landing does."""
        return self._world.landings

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
        if self._points_to_win is not None and self._score[seat] >= self._points_to_win:
            self._outcome = WON_BY[seat]

    @final
    def _set_score(self, first: int, second: int) -> None:
        """The score is now (`first`, `second`), for a score that is not counted point by point
        and may go down, like the Pinta's share of the area painted. It never ends the match.
        Once the match is over the score stays as it ended."""
        if not (0 <= first <= SCORE_MAX and 0 <= second <= SCORE_MAX):
            raise ValueError(f"scores must be in [0, {SCORE_MAX}], got {(first, second)}")
        if self._outcome is Outcome.PLAYING:
            self._score = (first, second)

    @final
    def _end_match(self) -> None:
        """End the match now, as the Pinta does when its time is up: the higher score wins, and
        level scores are a draw. From the next tick `_play` is not called. A match already over
        keeps its outcome."""
        if self._outcome is not Outcome.PLAYING:
            return
        first, second = self._score
        if first == second:
            self._outcome = Outcome.DRAW
        else:
            self._outcome = WON_BY[0] if first > second else WON_BY[1]
