import json
import math
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from typing import Any

from party.core.mixer_audio import MIXER_RATE, MONO, SOUNDS_DIR, sound_file
from party.core.services import Sound
from tools.make_sounds import (
    PEAK,
    SAMPLE_BYTES,
    SAMPLE_MAX,
    SOUND_SHAPES,
    SoundShape,
    Wave,
    load_shapes,
    make_sounds,
    synthesize,
)

RATE: int = 8_000  # samples per second: low, so a cycle is a whole number of samples and the tests run fast
GAME_RATE: int = 22_050  # the game's, where most cycles end between two samples
SQUARE_BEEP: SoundShape = SoundShape(Wave.SQUARE, 500, 500, 0.0, 0.1, 0.0, 1.0)  # 16 samples a cycle
GOOD_FIELDS: dict[str, Any] = {
    "wave": "square", "start_hz": 500, "end_hz": 500, "attack": 0.01, "sustain": 0.02, "decay": 0.03,
    "volume": 0.5,
}


def _file(**changed: Any) -> str:
    """A sounds file with every sound shaped as GOOD_FIELDS, except for `changed` in the first one."""
    shapes = {sound.name: dict(GOOD_FIELDS) for sound in Sound}
    shapes[next(iter(Sound)).name].update(changed)
    return json.dumps(shapes)


def _crossings(samples: array[int]) -> int:
    """How many times the wave goes from below zero to zero or above: once per cycle."""
    return sum(1 for before, after in zip(samples, samples[1:]) if before < 0 <= after)


class LoadShapesTest(unittest.TestCase):
    def test_the_games_file_shapes_every_sound(self) -> None:
        self.assertEqual(set(SOUND_SHAPES), set(Sound))

    def test_a_good_file_loads_the_numbers_it_has(self) -> None:
        shape = load_shapes(_file())[next(iter(Sound))]
        self.assertEqual(shape, SoundShape(Wave.SQUARE, 500.0, 500.0, 0.01, 0.02, 0.03, 0.5))
        self.assertAlmostEqual(shape.seconds, 0.06)

    def test_a_name_sound_does_not_have_is_refused(self) -> None:
        shapes = json.loads(_file())
        shapes["NO_SUCH_SOUND"] = GOOD_FIELDS
        with self.assertRaisesRegex(ValueError, "NO_SUCH_SOUND"):
            load_shapes(json.dumps(shapes))

    def test_a_sound_with_no_shape_is_refused(self) -> None:
        shapes = json.loads(_file())
        del shapes[Sound.GOAL.name]
        with self.assertRaisesRegex(ValueError, "GOAL"):
            load_shapes(json.dumps(shapes))

    def test_a_file_that_is_not_a_table_of_sounds_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            load_shapes("[]")

    def test_a_missing_field_is_refused(self) -> None:
        shapes = json.loads(_file())
        del shapes[Sound.GOAL.name]["decay"]
        with self.assertRaises(ValueError):
            load_shapes(json.dumps(shapes))

    def test_bad_values_are_refused(self) -> None:
        for changed in (
            {"wave": "triangle"}, {"start_hz": 0}, {"end_hz": -1}, {"attack": -0.1},
            {"attack": 0, "sustain": 0, "decay": 0}, {"volume": 0}, {"volume": 1.5},
            {"start_hz": math.inf}, {"sustain": math.inf}, {"volume": math.nan},  # JSON's Infinity and NaN
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                load_shapes(_file(**changed))


class SynthesizeTest(unittest.TestCase):
    def test_it_lasts_the_shapes_seconds(self) -> None:
        shape = SOUND_SHAPES[Sound.MENU_CONFIRM]
        self.assertEqual(len(synthesize(shape, RATE)), round(shape.seconds * RATE))

    def test_a_square_wave_at_full_volume_peaks_at_peak_and_no_higher(self) -> None:
        samples = synthesize(SQUARE_BEEP, RATE)
        self.assertEqual(max(samples), round(PEAK * SAMPLE_MAX))
        self.assertEqual(min(samples), -round(PEAK * SAMPLE_MAX))

    def test_no_sound_of_the_game_goes_over_its_share_of_the_peak(self) -> None:
        for sound, shape in SOUND_SHAPES.items():
            with self.subTest(sound=sound):
                loudest = max(abs(sample) for sample in synthesize(shape, RATE))
                self.assertLessEqual(loudest, round(PEAK * shape.volume * SAMPLE_MAX))
                self.assertGreater(loudest, 0)

    def test_the_frequency_gives_the_cycles(self) -> None:
        self.assertEqual(_crossings(synthesize(SQUARE_BEEP, RATE)), 50)  # 500 Hz for 0.1 s

    def test_a_rising_slide_has_more_cycles_at_the_end(self) -> None:
        rising = SoundShape(Wave.SAW, 200, 800, 0.0, 0.2, 0.0, 1.0)
        samples = synthesize(rising, RATE)
        half = len(samples) // 2
        self.assertGreater(_crossings(samples[half:]), _crossings(samples[:half]))

    def test_a_slide_makes_as_many_cycles_as_its_mean_pitch_does(self) -> None:
        rising = SoundShape(Wave.SAW, 200, 800, 0.0, 0.2, 0.0, 1.0)
        self.assertAlmostEqual(_crossings(synthesize(rising, RATE)), 100, delta=2)  # 500 Hz on average for 0.2 s

    def test_a_cycle_of_a_fraction_of_samples_keeps_its_pitch(self) -> None:
        beep = SoundShape(Wave.SQUARE, 880, 880, 0.0, 0.1, 0.0, 1.0)
        self.assertAlmostEqual(_crossings(synthesize(beep, GAME_RATE)), 88, delta=1)  # 25.06 samples a cycle

    def test_the_envelope_starts_and_ends_near_silence(self) -> None:
        shape = SoundShape(Wave.SQUARE, 500, 500, 0.01, 0.02, 0.05, 1.0)
        samples = synthesize(shape, RATE)
        loudest = round(PEAK * SAMPLE_MAX)
        self.assertEqual(samples[0], 0)
        self.assertLess(abs(samples[-1]), loudest / 100)  # the decay's last step, about 1/400 of the loudest
        self.assertEqual(max(abs(sample) for sample in samples), loudest)

    def test_the_volume_scales_the_peak(self) -> None:
        quiet = SoundShape(Wave.SQUARE, 500, 500, 0.0, 0.1, 0.0, 0.25)
        self.assertEqual(max(synthesize(quiet, RATE)), round(PEAK * 0.25 * SAMPLE_MAX))

    def test_each_wave_makes_its_own_samples(self) -> None:
        made = {
            wave: synthesize(SoundShape(wave, 500, 500, 0.0, 0.05, 0.0, 1.0), RATE).tobytes()
            for wave in Wave
        }
        self.assertEqual(len(set(made.values())), len(Wave))

    def test_the_noise_is_the_same_on_every_run(self) -> None:
        noise = SoundShape(Wave.NOISE, 1_000, 200, 0.0, 0.05, 0.05, 1.0)
        self.assertEqual(synthesize(noise, RATE), synthesize(noise, RATE))
        self.assertGreater(len(set(synthesize(noise, RATE))), 10)  # and it is noise: many values, not two


class MakeSoundsTest(unittest.TestCase):
    def test_the_saved_files_are_what_the_script_makes(self) -> None:
        for sound, shape in SOUND_SHAPES.items():
            with self.subTest(sound=sound), wave.open(str(SOUNDS_DIR / sound_file(sound)), "rb") as saved:
                same = saved.readframes(saved.getnframes()) == synthesize(shape, MIXER_RATE).tobytes()
                self.assertTrue(same, f"{sound_file(sound)} is not what the script makes: python -m tools.make_sounds")

    def test_every_file_is_16_bit_mono_at_the_games_rate(self) -> None:
        for sound in Sound:
            with self.subTest(sound=sound), wave.open(str(SOUNDS_DIR / sound_file(sound)), "rb") as saved:
                self.assertEqual(
                    (saved.getnchannels(), saved.getsampwidth(), saved.getframerate()), (MONO, SAMPLE_BYTES, MIXER_RATE),
                )

    def test_the_folder_has_a_file_for_each_sound_and_no_other(self) -> None:
        self.assertEqual(sorted(path.name for path in SOUNDS_DIR.glob("*.wav")), sorted(sound_file(sound) for sound in Sound))

    def test_saves_every_sound_where_it_is_told(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            paths = make_sounds(Path(folder) / "sounds")
            self.assertEqual(sorted(path.name for path in paths), sorted(sound_file(sound) for sound in Sound))
            self.assertTrue(all(path.is_file() for path in paths))
