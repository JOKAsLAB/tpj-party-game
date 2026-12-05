"""The real audio service: the game's sounds, loaded from WAV files once when the game starts and
played by pygame's mixer (sound, PyGame 101 p.14 and ficha; ADR 0055 and 0062). The files are made
outside the game, by `python -m tools.make_sounds`."""

from pathlib import Path

import pygame

from party.core.services import Audio, Sound

SOUNDS_DIR: Path = Path(__file__).resolve().parent.parent / "assets" / "sounds"
MIXER_RATE: int = 22_050  # samples per second, in the files and in the mixer asked for: plenty for short beeps
MIXER_SIZE: int = -16  # signed 16-bit samples, as the files hold them
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # the files' channels
UI_SOUNDS: frozenset[Sound] = frozenset({Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK, Sound.CODE_ACCEPTED})
UI_VOLUME: float = 0.6  # the interface under the game, which plays at full volume
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound


def sound_file(sound: Sound) -> str:
    """The name of `sound`'s file in SOUNDS_DIR."""
    return f"{sound.name.lower()}.wav"


def ask_for_mixer() -> None:
    """Ask for the mixer the files are written in, so loading them converts nothing. It must run
    before pygame.init, which opens the mixer; a sound device that gives another format gets each
    file converted to it as it loads."""
    pygame.mixer.pre_init(MIXER_RATE, MIXER_SIZE, MONO, MIXER_BUFFER)


class MixerAudio(Audio):
    """The real provider of the audio service (Service Locator, P4 pp.36-37): the game asks for
    `play(sound)` and never learns that this class exists. Every file is loaded at start, so `play`
    only starts a sound. The interface plays on its own channel, so scrolling a menu fast never
    takes a channel from the game."""

    __slots__ = ("_sounds", "_ui")

    def __init__(self, directory: Path = SOUNDS_DIR) -> None:
        """Needs the mixer open (pygame.init, after ask_for_mixer). Raises pygame.error when it is
        not or a file is broken, and FileNotFoundError when one is missing, so the caller can stay
        silent."""
        if pygame.mixer.get_init() is None:
            raise pygame.error("the mixer is not open")
        self._sounds: dict[Sound, pygame.mixer.Sound] = {
            sound: pygame.mixer.Sound(directory / sound_file(sound)) for sound in Sound
        }
        for sound in UI_SOUNDS:
            self._sounds[sound].set_volume(UI_VOLUME)
        pygame.mixer.set_num_channels(CHANNELS)
        pygame.mixer.set_reserved(UI_CHANNEL + 1)  # reserves channels 0 to UI_CHANNEL: they only play when asked for by number
        self._ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)

    def play(self, sound: Sound) -> None:
        if sound in UI_SOUNDS:
            self._ui.play(self._sounds[sound])
        else:
            self._sounds[sound].play()
