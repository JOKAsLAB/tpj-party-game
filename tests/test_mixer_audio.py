import os
import unittest
from dataclasses import replace
from unittest import mock

import pygame

from party.core.mixer_audio import (
    CHANNELS,
    GROUP_VOLUME,
    MIXER_BUFFER,
    MIXER_RATE,
    MIXER_SIZE,
    PITCHES,
    UI_CHANNEL,
    MixerAudio,
)
from party.core.services import Sound
from party.core.synth import SAMPLE_BYTES, SOUND_SHAPES, Group, SoundShape

STEREO: int = 2  # what a sound card gives on most PCs
CD_RATE: int = 44_100  # a rate a sound card may give instead of the one asked for
LASTING: float = 0.5  # seconds added to every sound: still playing when the test reads it, however slow the PC
SHAPES: dict[Sound, SoundShape] = {
    sound: replace(shape, sustain=shape.sustain + LASTING) for sound, shape in SOUND_SHAPES.items()
}
UNSIGNED_8_BIT: int = 8  # a format the synthesizer's samples do not fit
VOLUME_STEP: float = 1 / 128  # SDL_mixer keeps a volume as a whole number from 0 to 128: 0.6 comes back as 76/128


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
            MixerAudio(SOUND_SHAPES)

    def test_a_mixer_of_another_sample_size_is_refused(self) -> None:
        _open_mixer(self, size=UNSIGNED_8_BIT, channels=1)
        with self.assertRaisesRegex(pygame.error, "8-bit"):
            MixerAudio(SOUND_SHAPES)


class MixerAudioTest(unittest.TestCase):
    def setUp(self) -> None:
        _open_mixer(self)
        self.audio: MixerAudio = MixerAudio(SHAPES)
        self.ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)

    def _variants(self, sound: Sound) -> list[bytes]:
        """The raw samples of each of `sound`'s pitches, made the way `play` will start them."""
        played: list[bytes] = []
        for _ in PITCHES:
            self.audio.play(sound)
            playing = self.ui.get_sound()
            assert playing is not None
            played.append(playing.get_raw())
        return played

    def test_every_sound_lasts_its_shapes_seconds_on_every_channel_of_the_card(self) -> None:
        self.audio.play(Sound.MENU_CONFIRM)
        playing = self.ui.get_sound()
        assert playing is not None
        samples = round(SHAPES[Sound.MENU_CONFIRM].seconds * MIXER_RATE)
        self.assertEqual(len(playing.get_raw()), samples * SAMPLE_BYTES * STEREO)

    def test_a_card_at_another_rate_gets_sounds_made_at_its_rate(self) -> None:
        _open_mixer(self, rate=CD_RATE)
        audio = MixerAudio(SHAPES)
        audio.play(Sound.MENU_CONFIRM)
        playing = pygame.mixer.Channel(UI_CHANNEL).get_sound()
        assert playing is not None
        samples = round(SHAPES[Sound.MENU_CONFIRM].seconds * CD_RATE)
        self.assertEqual(len(playing.get_raw()), samples * SAMPLE_BYTES * STEREO)  # same length in seconds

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

    def test_a_repeated_sound_takes_each_pitch_in_turn_then_starts_over(self) -> None:
        first_round = self._variants(Sound.MENU_MOVE)
        self.assertEqual(len(set(first_round)), len(PITCHES))  # three different pitches
        self.assertEqual(self._variants(Sound.MENU_MOVE), first_round)  # the same three, in the same order

    def test_each_sound_keeps_its_own_turn(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        moved = self._variants(Sound.MENU_BACK)
        self.audio.play(Sound.MENU_MOVE)
        self.assertEqual(self._variants(Sound.MENU_BACK), moved)  # MENU_MOVE did not move MENU_BACK's turn

    def test_the_interface_plays_under_the_game(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        ui = self.ui.get_sound()
        assert ui is not None
        self.assertAlmostEqual(ui.get_volume(), GROUP_VOLUME[Group.UI], delta=VOLUME_STEP)
        self.audio.play(Sound.GOAL)
        game = pygame.mixer.Channel(UI_CHANNEL + 1).get_sound()  # the first channel the game may take
        assert game is not None
        self.assertAlmostEqual(game.get_volume(), GROUP_VOLUME[Group.GAME], delta=VOLUME_STEP)
        self.assertLess(GROUP_VOLUME[Group.UI], GROUP_VOLUME[Group.GAME])

    def test_the_mixer_has_the_channels_asked_for(self) -> None:
        self.assertEqual(pygame.mixer.get_num_channels(), CHANNELS)

    def test_a_mono_card_gets_each_sample_once(self) -> None:
        _open_mixer(self, channels=1)
        audio = MixerAudio(SHAPES)
        audio.play(Sound.MENU_CONFIRM)
        playing = pygame.mixer.Channel(UI_CHANNEL).get_sound()
        assert playing is not None
        samples = round(SHAPES[Sound.MENU_CONFIRM].seconds * MIXER_RATE)
        self.assertEqual(len(playing.get_raw()), samples * SAMPLE_BYTES)
