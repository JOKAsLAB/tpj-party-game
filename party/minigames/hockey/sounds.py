"""The hockey's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.services import Sound, services
from party.minigames.hockey.simulation import waiting_server
from party.minigames.hockey.state import HockeyEvent, HockeyState

HIT_SOUNDS: tuple[tuple[HockeyEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (HockeyEvent.PUCK_HIT_PADDLE, Sound.PUCK_HIT_PADDLE),
    (HockeyEvent.PUCK_HIT_WALL, Sound.PUCK_HIT_WALL),
    (HockeyEvent.POWERUP_TAKEN, Sound.POWERUP_TAKEN),
)


class HockeySounds:
    """The hockey's actions as sounds, as the renderer shows them as pictures: it reads the states
    and never changes them (ADR 0008), against the AI or in a room, on the host or the guest. Each
    frame it hears every state the frame made, oldest first, so a frame that ran two ticks misses
    neither, and it plays each sound at most once a frame. A hit sounds on the first tick of a
    contact: a paddle pushing the puck along touches it on many ticks in a row, which would be a
    buzz of up to 60 sounds a second. The serve sounds on the first state with the puck waiting for
    it (`waiting_server`), not on the SERVE bit, for the reason MatchEvents reads the score: the
    guest may lose the serve's state. The goal and the end are not here: they sound from the game
    events (ADR 0033). It asks the Service Locator for the audio as it plays (P4 pp.36-37; ADR 0056)."""

    __slots__ = ("_last_events", "_last_waiting")

    def __init__(self) -> None:
        self._last_events: HockeyEvent = HockeyEvent(0)  # the bits of the last state heard
        self._last_waiting: bool = False  # whether the puck waited for a serve in that state

    def start(self, first: HockeyState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._last_events = first.events
        self._last_waiting = waiting_server(first.puck) is not None

    def hear(self, states: Sequence[HockeyState]) -> None:
        """Play what started in the states of one frame, given oldest first."""
        started = HockeyEvent(0)  # the bits that were off in the state before and are on now
        served = False
        last_events, last_waiting = self._last_events, self._last_waiting
        for state in states:
            started |= state.events & ~last_events
            waiting = waiting_server(state.puck) is not None
            served = served or (waiting and not last_waiting)
            last_events, last_waiting = state.events, waiting
        self._last_events, self._last_waiting = last_events, last_waiting
        audio = services.get_audio()
        for event, sound in HIT_SOUNDS:
            if event in started:
                audio.play(sound)
        if served:
            audio.play(Sound.PUCK_SERVED)
