"""Makes the game's sounds and saves them as WAV in party/assets/sounds/, where MixerAudio loads
them (ADR 0055 and 0062): a small synthesizer of the sfxr kind (one wave, a volume envelope, a
pitch that slides), with each sound's numbers in sounds.json, beside this file. The files are
16-bit and mono at the game's MIXER_RATE, written with the standard library's `wave`, and come out
the same on every run: the noise has a fixed seed. A test checks the saved files against what this
makes.

Run from the repository root: python -m tools.make_sounds
"""

import json
import math
import random
import wave
from array import array
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from party.core.data import field
from party.core.mixer_audio import MIXER_RATE, MONO, SOUNDS_DIR, sound_file
from party.core.services import Sound

SOUNDS_FILE: Path = Path(__file__).with_name("sounds.json")
SAMPLE_MAX: int = 32_767  # the loudest 16-bit sample
PEAK: float = 0.5  # every sound peaks at this share of SAMPLE_MAX (-6 dBFS): two at once reach the top, at most one step over
NOISE_SEED: int = 7  # the noise is the same on every run: a sound never changes between two games
SAMPLE_BYTES: int = 2  # one 16-bit sample


class Wave(Enum):
    """The shape of one cycle: square and saw buzz (the 8-bit sound), sine is soft, noise hisses."""

    SQUARE = "square"
    SAW = "saw"
    SINE = "sine"
    NOISE = "noise"


@dataclass(frozen=True, slots=True)
class SoundShape:
    """One sound as numbers, which the synthesizer turns into samples. Adding a sound is a few
    lines of JSON and a name in `Sound`."""

    wave: Wave
    start_hz: float  # the pitch at the start; it slides in a straight line to end_hz
    end_hz: float
    attack: float  # seconds rising from silence to full volume
    sustain: float  # seconds at full volume
    decay: float  # seconds falling back to silence
    volume: float  # share of PEAK, from 0 to 1

    @property
    def seconds(self) -> float:
        return self.attack + self.sustain + self.decay


def load_shapes(text: str) -> dict[Sound, SoundShape]:
    """Read every sound's shape from JSON text. A mistake in the file (a name `Sound` does not
    have, a `Sound` with no shape, a wave that does not exist, a time below zero, a pitch
    or volume out of range, JSON's Infinity or NaN) raises ValueError while loading, not a silence
    in the middle of a match."""
    table = json.loads(text)
    if not isinstance(table, dict):
        raise ValueError("the sounds file must be a table of sounds by name")
    shapes: dict[Sound, SoundShape] = {}
    for name, fields in table.items():
        if name not in Sound.__members__:
            raise ValueError(f"unknown sound {name!r}")
        shapes[Sound[name]] = _shape(name, fields)
    missing = [sound.name for sound in Sound if sound not in shapes]
    if missing:
        raise ValueError(f"no shape for {', '.join(missing)}")
    return shapes


def _shape(name: str, fields: dict[str, Any]) -> SoundShape:
    wave = Wave(field(fields, "wave"))
    start_hz, end_hz = float(field(fields, "start_hz")), float(field(fields, "end_hz"))
    attack, sustain, decay = (float(field(fields, key)) for key in ("attack", "sustain", "decay"))
    volume = float(field(fields, "volume"))
    if not all(math.isfinite(number) for number in (start_hz, end_hz, attack, sustain, decay, volume)):
        raise ValueError(f"{name}: every number must be finite")
    if start_hz <= 0 or end_hz <= 0:
        raise ValueError(f"{name}: the pitch must be above 0 Hz, got {start_hz} and {end_hz}")
    if min(attack, sustain, decay) < 0 or attack + sustain + decay <= 0:
        raise ValueError(f"{name}: the times must be 0 or more, and not all 0")
    if not 0 < volume <= 1:
        raise ValueError(f"{name}: volume must be in (0, 1], got {volume}")
    return SoundShape(wave, start_hz, end_hz, attack, sustain, decay, volume)


def synthesize(shape: SoundShape, rate: int) -> array[int]:
    """The samples of `shape`, 16-bit and mono, `rate` per second. The phase adds up sample by
    sample, so the slide from start_hz to end_hz is smooth, without a click; the noise holds each
    random value for one cycle, so its pitch also slides."""
    count = max(1, round(shape.seconds * rate))
    samples = array("h", bytes(count * SAMPLE_BYTES))
    noise = random.Random(NOISE_SEED)
    held = noise.uniform(-1.0, 1.0)
    attack_end = shape.attack * rate
    decay_start = (shape.attack + shape.sustain) * rate
    decay_length = shape.decay * rate
    loudest = PEAK * shape.volume * SAMPLE_MAX
    phase = 0.0
    for i in range(count):
        hz = shape.start_hz + (shape.end_hz - shape.start_hz) * i / count
        phase += hz / rate
        if phase >= 1.0:
            phase -= math.floor(phase)
            held = noise.uniform(-1.0, 1.0)
        if i < attack_end:
            envelope = i / attack_end
        elif i < decay_start:
            envelope = 1.0
        else:
            envelope = max(0.0, 1.0 - (i - decay_start) / decay_length) if decay_length else 0.0
        samples[i] = round(loudest * envelope * _wave(shape.wave, phase, held))
    return samples


def _wave(wave: Wave, phase: float, held: float) -> float:
    """The wave's value, from -1 to 1, at `phase` of its cycle (0 to 1)."""
    match wave:
        case Wave.SQUARE:
            return 1.0 if phase < 0.5 else -1.0
        case Wave.SAW:
            return 2.0 * phase - 1.0
        case Wave.SINE:
            return math.sin(2.0 * math.pi * phase)
        case Wave.NOISE:
            return held


SOUND_SHAPES: dict[Sound, SoundShape] = load_shapes(SOUNDS_FILE.read_text(encoding="utf-8"))


def make_sounds(directory: Path, shapes: Mapping[Sound, SoundShape] = SOUND_SHAPES) -> tuple[Path, ...]:
    """Make every sound and save it as WAV in `directory`; the paths saved. WAV keeps its samples
    little-endian, and `wave` writes them so on any processor."""
    directory.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for sound, shape in shapes.items():
        samples = synthesize(shape, MIXER_RATE)
        path = directory / sound_file(sound)
        with wave.open(str(path), "wb") as out:
            out.setnchannels(MONO)
            out.setsampwidth(SAMPLE_BYTES)
            out.setframerate(MIXER_RATE)
            out.writeframes(samples.tobytes())
        saved.append(path)
    return tuple(saved)


def main() -> None:
    for path in make_sounds(SOUNDS_DIR):
        with wave.open(str(path), "rb") as made:
            seconds = made.getnframes() / made.getframerate()
        print(f"{path.name}: {seconds:.3f} s, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
