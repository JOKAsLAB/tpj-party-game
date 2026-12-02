"""The real audio service: the sounds of sounds.json, made once when the game starts and played by
pygame's mixer (sound, PyGame 101 p.14 and ficha; ADR 0055)."""

from array import array

import pygame

from party.core.services import Audio, Sound
from party.core.synth import Group, SoundShape, synthesize

MIXER_RATE: int = 22_050  # samples per second: plenty for short beeps, and quick to make
MIXER_SIZE: int = -16  # signed 16-bit samples, what synthesize makes
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # what the synthesizer makes; MixerAudio copies it to every channel the card gives
PITCHES: tuple[float, ...] = (1.0, 1.04, 0.96)  # each sound in three pitches (±4%), played in turn
GROUP_VOLUME: dict[Group, float] = {Group.UI: 0.6, Group.GAME: 1.0}  # the interface under the game
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound


def ask_for_mixer() -> None:
    """Ask for the mixer the synthesizer's samples fit. It must run before pygame.init, which opens
    the mixer; the sound device may still give another format, which MixerAudio checks."""
    pygame.mixer.pre_init(MIXER_RATE, MIXER_SIZE, MONO, MIXER_BUFFER)


class MixerAudio(Audio):
    """The real provider of the audio service (Service Locator, P4 pp.36-37): the game asks for
    `play(sound)` and never learns that this class exists. Every sound is made at start, in each
    of PITCHES, so `play` only starts one: a repeated sound changes pitch each time, which tires
    less than the same beep. The interface plays on its own channel, so scrolling a menu fast
    never takes a channel from the game."""

    __slots__ = ("_variants", "_turns", "_groups", "_ui")

    def __init__(self, shapes: dict[Sound, SoundShape]) -> None:
        """Needs the mixer open (pygame.init, after ask_for_mixer). Raises pygame.error when it is
        not, or when the device gave a format other than 16-bit, so the caller can stay silent."""
        mixer = pygame.mixer.get_init()
        if mixer is None:
            raise pygame.error("the mixer is not open")
        rate, size, channels = mixer
        if size != MIXER_SIZE:
            raise pygame.error(f"the mixer gave {size}-bit samples, not {MIXER_SIZE}")
        self._variants: dict[Sound, tuple[pygame.mixer.Sound, ...]] = {}
        self._groups: dict[Sound, Group] = {}
        for sound, shape in shapes.items():
            self._variants[sound] = tuple(
                _mixer_sound(synthesize(shape, rate, pitch), channels, GROUP_VOLUME[shape.group])
                for pitch in PITCHES
            )
            self._groups[sound] = shape.group
        self._turns: dict[Sound, int] = dict.fromkeys(shapes, 0)
        pygame.mixer.set_num_channels(CHANNELS)
        pygame.mixer.set_reserved(UI_CHANNEL + 1)  # reserves channels 0 to UI_CHANNEL: they only play when asked for by number
        self._ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)

    def play(self, sound: Sound) -> None:
        turn = self._turns[sound]
        self._turns[sound] = (turn + 1) % len(PITCHES)
        variant = self._variants[sound][turn]
        if self._groups[sound] is Group.UI:
            self._ui.play(variant)
        else:
            variant.play()


def _mixer_sound(samples: array[int], channels: int, volume: float) -> pygame.mixer.Sound:
    """A pygame sound from mono samples, each one repeated on every channel the mixer has."""
    if channels > 1:
        samples = array("h", (sample for sample in samples for _ in range(channels)))
    made = pygame.mixer.Sound(buffer=samples.tobytes())
    made.set_volume(volume)
    return made
