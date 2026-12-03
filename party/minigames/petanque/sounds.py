"""The petanque's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.services import Sound, services
from party.minigames.petanque.simulation import score_round
from party.minigames.petanque.state import CHARGE_MAX, PetanqueEvent, PetanqueState, Phase

EVENT_SOUNDS: tuple[tuple[PetanqueEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (PetanqueEvent.THROW, Sound.BALL_THROWN),
    (PetanqueEvent.LAND, Sound.BALL_LANDED),
    (PetanqueEvent.BALL_HIT, Sound.BALLS_CLACK),
    (PetanqueEvent.JACK_HIT, Sound.JACK_HIT),
    (PetanqueEvent.STONE_HIT, Sound.PUCK_HIT_WALL),  # a stone sounds as the hockey's walls: hitting something still
    (PetanqueEvent.OUT, Sound.BALL_OUT),
    (PetanqueEvent.UNDO, Sound.THROW_UNDONE),
)
HITS: PetanqueEvent = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT


class PetanqueSounds:
    """The petanque's actions as sounds, as PaintSounds plays the Pinta's (ADR 0057): it reads the
    states of each frame, oldest first, and never changes them (ADR 0008), on the host or the guest,
    and plays each sound at most once a frame. A throw, a landing, a ball out and an undo are facts
    of one tick, so every state that carries their bit counts, as the Pinta's. A hit sounds on the
    first tick of a run of ticks with its bit, as the hockey's (ADR 0056): balls piled up pass a hit
    on to each other over several ticks in a row, one clack to the ear, which would be a buzz. A
    state the guest lost by UDP loses that tick's bits. The rest is read from what every state
    shows, so it sounds even when the state where it changed was lost: a charge is full on the
    first state at CHARGE_MAX, a round with no points sounds as its phase turns to ROUND_OVER with
    nobody holding the point (`score_round`, the same test the renderer makes), and a new round as
    the phase leaves ROUND_OVER, as the hockey's serve. A round with points needs nothing here: the
    score going up plays the goal (GOAL_SCORED). It asks the Service Locator for the audio as it
    plays (P4 pp.36-37; ADR 0058)."""

    __slots__ = ("_last_events", "_phase", "_was_full")

    def __init__(self) -> None:
        self._last_events: PetanqueEvent = PetanqueEvent(0)  # the bits of the last state heard
        self._phase: Phase = Phase.AIMING  # its phase
        self._was_full: bool = False  # whether the thrower's charge was at CHARGE_MAX in it

    def start(self, first: PetanqueState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._last_events = first.events
        self._phase = first.phase
        self._was_full = first.charge >= CHARGE_MAX

    def hear(self, states: Sequence[PetanqueState]) -> None:
        """Play what happened in the states of one frame, given oldest first."""
        happened = PetanqueEvent(0)
        filled = void = new_round = False
        last_events, phase, was_full = self._last_events, self._phase, self._was_full
        for state in states:
            happened |= state.events & ~(last_events & HITS)  # a hit already on in the state before goes on
            last_events = state.events
            at_full = state.charge >= CHARGE_MAX
            filled = filled or (at_full and not was_full)
            was_full = at_full
            if state.phase is not phase:
                if state.phase is Phase.ROUND_OVER:
                    void = void or score_round(state.jack, state.balls)[0] is None
                elif phase is Phase.ROUND_OVER:
                    new_round = True
                phase = state.phase
        self._last_events, self._phase, self._was_full = last_events, phase, was_full
        audio = services.get_audio()
        for event, sound in EVENT_SOUNDS:
            if event in happened:
                audio.play(sound)
        if filled:
            audio.play(Sound.CHARGE_FULL)
        if void:
            audio.play(Sound.ROUND_VOID)
        if new_round:
            audio.play(Sound.PUCK_SERVED)
