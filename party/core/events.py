"""Game events: the facts a match's states show, as pygame events of our own, and who hears them."""

from collections.abc import Callable
from typing import Any

import pygame

from party.core.state import Outcome, ScoreKind, State

# Event types of our own (P7 pp.16-17), reserved once, as the module loads: pygame hands them out
# from its user range, so they never clash with the window's events nor with each other.
GOAL_SCORED: int = pygame.event.custom_type()  # fields: seat, score, tick
MATCH_OVER: int = pygame.event.custom_type()  # fields: outcome, score, tick

Handler = Callable[[pygame.event.Event], None]
Post = Callable[[pygame.event.Event], object]


class GameEvents:
    """Observer (P4 pp.12-14), the functional way of p.14: handlers subscribe to an event type, and
    whoever publishes knows none of them. Delivery is queued, through an Event Queue (P4 pp.34-35;
    P7 p.12): `publish` posts the event to pygame's queue, and the window loop, which empties that
    queue once at the start of each frame (P7 p.13), hands each game event to `dispatch`. A handler
    thus sees an event at the start of the frame after the one that published it, with that
    frame's states already made (P7 p.26).
    `post` is pygame's, which needs the window; a test gives one that keeps the events in a list."""

    __slots__ = ("_post", "_handlers")

    def __init__(self, post: Post = pygame.event.post) -> None:
        self._post: Post = post
        self._handlers: dict[int, list[Handler]] = {GOAL_SCORED: [], MATCH_OVER: []}

    def publish(self, event: pygame.event.Event) -> None:
        """Queue a game event for the next frame's handlers."""
        self._handlers_of(event.type)  # only game events: a typo in a type fails here, not in silence
        self._post(event)

    def subscribe(self, event_type: int, handler: Handler) -> None:
        """Have `handler` called with each event of `event_type`. Subscribing the same handler
        twice is the bug of P7 p.25, the reaction running twice, so it raises."""
        handlers = self._handlers_of(event_type)
        if handler in handlers:
            raise ValueError(f"{handler!r} already hears event type {event_type}")
        handlers.append(handler)

    def unsubscribe(self, event_type: int, handler: Handler) -> None:
        """Stop calling `handler`. Whoever subscribed unsubscribes (P7 p.25); a handler that was
        not subscribed raises, so a screen that leaves without having come in shows up in a test."""
        self._handlers_of(event_type).remove(handler)

    def dispatch(self, event: pygame.event.Event) -> bool:
        """Call the handlers of one event taken from the queue, in the order they subscribed;
        returns whether it was a game event. They run over a copy of the list, so a handler that
        takes another off this same list does not make the loop skip the next one. None of the
        game's handlers does that today (the end of a match takes the HUD off the goal's list, not
        the end's): the copy is a guard for the one that will."""
        handlers = self._handlers.get(event.type)
        if handlers is None:
            return False
        for handler in tuple(handlers):
            handler(event)
        return True

    def _handlers_of(self, event_type: int) -> list[Handler]:
        handlers = self._handlers.get(event_type)
        if handlers is None:
            raise ValueError(f"{event_type} is not a game event type")
        return handlers


class MatchEvents:
    """The producer of a match's game events (P7 p.3): it compares each state it is shown with the
    last one and publishes what changed, once. The facts come from the score and the outcome, which
    every state carries, and not from the GOAL bit, which only the goal's tick carries: the guest
    gets the states by UDP and may lose that one (ADR 0027), but the next state has the new score.
    For the same reason, one look per frame is enough: a score that went up stays up. A point
    that goes up is a goal only where the score counts points (`ScoreKind.POINTS`, the hockey); the
    Pinta's score is its share of the area painted, which goes up and down all match, so it has no
    goals, only the end (ADR 0037)."""

    __slots__ = ("_events", "_last")

    def __init__(self, events: GameEvents) -> None:
        self._events: GameEvents = events
        self._last: State[Any] | None = None  # the last state shown, None before a match

    def start(self, first: State[Any]) -> None:
        """Follow a new match from its first state, which says nothing happened yet."""
        self._last = first

    def watch(self, state: State[Any]) -> None:
        """Publish what changed since the last state: each seat's goal first, then the end, in the
        order they happened, as the goal that wins a match comes before its end."""
        last = self._last
        if last is None:
            raise RuntimeError("no match: start must come before watch")
        # most frames have no goal, and make nothing to find that out
        if state.SCORE_KIND is ScoreKind.POINTS and state.score != last.score:
            for seat, (before, after) in enumerate(zip(last.score, state.score)):
                if after > before:
                    self._events.publish(
                        pygame.event.Event(GOAL_SCORED, seat=seat, score=state.score, tick=state.tick)
                    )
        if last.outcome is Outcome.PLAYING and state.outcome is not Outcome.PLAYING:
            self._events.publish(
                pygame.event.Event(MATCH_OVER, outcome=state.outcome, score=state.score, tick=state.tick)
            )
        self._last = state
