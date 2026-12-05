import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import ClassVar
from unittest import mock

import pygame

from party.core.mixer_audio import (
    CHANNELS,
    MIXER_BUFFER,
    MIXER_RATE,
    MIXER_SIZE,
    UI_CHANNEL,
    UI_VOLUME,
    MixerAudio,
)
from party.core.services import Sound
from tools.make_sounds import SOUND_SHAPES, SoundShape, make_sounds

STEREO: int = 2  # what a sound card gives on most PCs
CD_RATE: int = 44_100  # a rate a sound card may give instead of the one asked for
LASTING: float = 0.5  # seconds added to every sound: still playing when the test reads it, however slow the PC
SHAPES: dict[Sound, SoundShape] = {
    sound: replace(shape, sustain=shape.sustain + LASTING) for sound, shape in SOUND_SHAPES.items()
}
UNSIGNED_8_BIT: int = 8  # a sample format other than the files'
FULL_VOLUME: float = 1.0  # what a sound plays at unless told otherwise
VOLUME_STEP: float = 1 / 128  # SDL_mixer keeps a volume as a whole number from 0 to 128: 0.6 comes back as 76/128
LENGTH_PLACES: int = 3  # a converted sound may gain or lose a few samples: well under a millisecond
CARD_FORMATS: tuple[tuple[int, int, int], ...] = (  # sample size, channels and rate a card may give
    (MIXER_SIZE, 1, MIXER_RATE),  # the files' own: nothing to convert
    (MIXER_SIZE, STEREO, MIXER_RATE),
    (MIXER_SIZE, STEREO, CD_RATE),
    (UNSIGNED_8_BIT, 1, MIXER_RATE),
)


def _open_mixer(
    test: unittest.TestCase, size: int = MIXER_SIZE, channels: int = STEREO, rate: int = MIXER_RATE,
) -> None:
    """Open a mixer with no sound card behind it, closed again when the test ends."""
    pygame.mixer.quit()  # one left open would keep its own format
    test.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
    pygame.mixer.init(rate, size, channels, MIXER_BUFFER)
    test.addCleanup(pygame.mixer.quit)


class MixerAudioRefusesTest(unittest.TestCase):
    def test_a_closed_mixer_is_refused(self) -> None:
        pygame.mixer.quit()
        with self.assertRaisesRegex(pygame.error, "not open"):
            MixerAudio()


class MixerAudioTest(unittest.TestCase):
    folder: ClassVar[Path]

    @classmethod
    def setUpClass(cls) -> None:
        """The sounds, LASTING longer, saved once in a folder of the class's own."""
        cls.folder = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        make_sounds(cls.folder, SHAPES)

    def setUp(self) -> None:
        _open_mixer(self)
        self.audio: MixerAudio = MixerAudio(self.folder)
        self.ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)

    def test_a_card_of_another_format_gets_each_file_converted_to_its_own(self) -> None:
        for size, channels, rate in CARD_FORMATS:
            with self.subTest(size=size, channels=channels, rate=rate):
                _open_mixer(self, size, channels, rate)
                MixerAudio(self.folder).play(Sound.MENU_CONFIRM)
                playing = pygame.mixer.Channel(UI_CHANNEL).get_sound()
                assert playing is not None
                # the length comes from the samples held and the card's format: read in the wrong one, it would be off
                self.assertAlmostEqual(playing.get_length(), SHAPES[Sound.MENU_CONFIRM].seconds, places=LENGTH_PLACES)

    def test_an_interface_sound_plays_on_its_own_channel(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        self.assertTrue(self.ui.get_busy())

    def test_a_game_sound_never_takes_the_interfaces_channel(self) -> None:
        for _ in range(CHANNELS):  # more than the channels left to it: the last ones find none free
            self.audio.play(Sound.GOAL)
        self.assertFalse(self.ui.get_busy())

    def test_the_next_interface_sound_cuts_the_last_one(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        self.audio.play(Sound.MENU_BACK)
        playing = self.ui.get_sound()
        assert playing is not None
        self.assertAlmostEqual(playing.get_length(), SHAPES[Sound.MENU_BACK].seconds, places=3)

    def test_the_interface_plays_under_the_game(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        ui = self.ui.get_sound()
        assert ui is not None
        self.assertAlmostEqual(ui.get_volume(), UI_VOLUME, delta=VOLUME_STEP)
        self.audio.play(Sound.GOAL)
        game = pygame.mixer.Channel(UI_CHANNEL + 1).get_sound()  # the first channel the game may take
        assert game is not None
        self.assertAlmostEqual(game.get_volume(), FULL_VOLUME, delta=VOLUME_STEP)
        self.assertLess(UI_VOLUME, FULL_VOLUME)

    def test_the_mixer_has_the_channels_asked_for(self) -> None:
        self.assertEqual(pygame.mixer.get_num_channels(), CHANNELS)
