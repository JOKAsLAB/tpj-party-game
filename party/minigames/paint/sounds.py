"""The Pinta's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.minigame import PLAYERS
from party.core.services import Sound, services
from party.minigames.paint.state import FULL_CHARGE, USUAL_SHOT, PaintEvent, PaintState

EVENT_SOUNDS: tuple[tuple[PaintEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (PaintEvent.SHOT, Sound.PAINT_SHOT),
    (PaintEvent.SPLAT, Sound.PAINT_SPLAT),
    (PaintEvent.DRIP, Sound.PAINT_DRIP),
)


class PaintSounds:
    """The Pinta's actions as sounds, as HockeySounds plays the hockey's (ADR 0056): it reads the
    states of each frame, oldest first, and never changes them (ADR 0008), on the host or the guest,
    and plays each sound at most once a frame. A bit of the Pinta's events is a fact of one tick
    (a shot, a splat, the drops of a splash landing), not a contact that lasts, so every state that
    carries it counts: two shots on two ticks in a row are two shots. The guest gets each state
    once (GuestMatch.frame_states), so no state is heard twice; a state it lost by UDP loses that
    tick's bits, as the hockey's hits. The pick-up and the charge are read from what every state
    shows, as the hockey's serve: a pick-up shows when the floor gets one and is taken when the
    floor loses it (a pick-up never leaves otherwise), a picked-up kind of shot ends when the player
    holds the usual one again, and a charge is full on the first state at FULL_CHARGE. Those sound
    even when the state where they changed was lost. It asks the Service Locator for the audio as
    it plays (P4 pp.36-37; ADR 0057)."""

    __slots__ = ("_pickup_shown", "_powered", "_was_full")

    def __init__(self) -> None:
        self._pickup_shown: bool = False  # whether the last state heard had a pick-up on the floor
        self._powered: list[bool] = [False] * PLAYERS  # each seat holding a picked-up kind of shot in it
        self._was_full: list[bool] = [False] * PLAYERS  # each seat's charge at FULL_CHARGE in it

    def start(self, first: PaintState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._pickup_shown = first.pickup is not None
        for seat, player in enumerate(first.players):
            self._powered[seat] = player.shot != USUAL_SHOT
            self._was_full[seat] = player.charge >= FULL_CHARGE

    def hear(self, states: Sequence[PaintState]) -> None:
        """Play what happened in the states of one frame, given oldest first."""
        happened = PaintEvent(0)
        shown = taken = ended = filled = False
        pickup_shown, powered, was_full = self._pickup_shown, self._powered, self._was_full
        for state in states:
            happened |= state.events
            on_floor = state.pickup is not None
            shown = shown or (on_floor and not pickup_shown)
            taken = taken or (pickup_shown and not on_floor)
            pickup_shown = on_floor
            for seat, player in enumerate(state.players):
                holds = player.shot != USUAL_SHOT
                ended = ended or (powered[seat] and not holds)
                powered[seat] = holds
                at_full = player.charge >= FULL_CHARGE
                filled = filled or (at_full and not was_full[seat])
                was_full[seat] = at_full
        self._pickup_shown = pickup_shown
        audio = services.get_audio()
        for event, sound in EVENT_SOUNDS:
            if event in happened:
                audio.play(sound)
        if shown:
            audio.play(Sound.POWERUP_SHOWN)
        if taken:
            audio.play(Sound.POWERUP_TAKEN)
        if ended:
            audio.play(Sound.POWERUP_ENDED)
        if filled:
            audio.play(Sound.CHARGE_FULL)
