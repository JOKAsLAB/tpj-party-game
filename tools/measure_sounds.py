"""Cost of making the game's sounds when it starts: the sounds line of the README's Measurements.

Method. The game's mixer format (MIXER_RATE, 16-bit) on SDL's dummy driver, with no sound card:
the samples are the same, and the time is the PC's, not the card's. It opens twice: mono, which
the game asks for, and stereo, which most cards give instead. Each time is taken REPEATS times,
the fastest repeat counting, with the median beside it: first the synthesizer alone (every sound
in every pitch, as samples in Python), which does not depend on the channels; then, for each
format, the whole MixerAudio, which adds the copy to the card's channels and the pygame sounds,
and the memory the sounds hold, counted from their samples.

Run from the repository root: python -m tools.measure_sounds
"""

import os
import statistics
import time

import pygame

from party.core.mixer_audio import MIXER_BUFFER, MIXER_RATE, MIXER_SIZE, MONO, PITCHES, MixerAudio
from party.core.synth import SAMPLE_BYTES, SOUND_SHAPES, synthesize

REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_MS: int = 1_000_000
BYTES_PER_KIB: int = 1024
STEREO: int = 2  # what most sound cards give, whatever the game asks for


def _synth_ms(rate: int) -> list[float]:
    """Milliseconds to make every sound in every pitch, in each repeat."""
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for shape in SOUND_SHAPES.values():
            for pitch in PITCHES:
                synthesize(shape, rate, pitch)
        results.append((time.perf_counter_ns() - started) / NS_PER_MS)
    return results


def _build_ms() -> list[float]:
    """Milliseconds to make the whole audio service, in each repeat."""
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        MixerAudio(SOUND_SHAPES)
        results.append((time.perf_counter_ns() - started) / NS_PER_MS)
    return results


def _held_bytes(rate: int, channels: int) -> int:
    """Bytes of samples the sounds hold: as many as synthesize makes, once per channel of the card."""
    samples = sum(len(synthesize(shape, rate, pitch)) for shape in SOUND_SHAPES.values() for pitch in PITCHES)
    return samples * SAMPLE_BYTES * channels


def _line(name: str, times: list[float]) -> str:
    return f"{name}: {min(times):.1f} ms (median {statistics.median(times):.1f} ms)"


def _measure_mixer(channels: int) -> None:
    """The whole MixerAudio and its memory, on a mixer opened with `channels`, as a card may give it."""
    pygame.mixer.init(MIXER_RATE, MIXER_SIZE, channels, MIXER_BUFFER)
    try:
        mixer = pygame.mixer.get_init()
        assert mixer is not None  # the init above opened it, or raised
        rate, _, given = mixer
        print(f"mixer: {rate} Hz, {given} channel(s)")
        print(_line("  whole MixerAudio", _build_ms()))
        print(f"  memory held by the sounds: {_held_bytes(rate, given) / BYTES_PER_KIB:.0f} KiB")
    finally:
        pygame.mixer.quit()


def main() -> None:
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    sounds = len(SOUND_SHAPES) * len(PITCHES)
    seconds = sum(shape.seconds for shape in SOUND_SHAPES.values()) * len(PITCHES)
    print(f"{len(SOUND_SHAPES)} sounds x {len(PITCHES)} pitches = {sounds}, {seconds:.2f} s of sound")
    print(_line(f"synthesizer alone, at {MIXER_RATE} Hz", _synth_ms(MIXER_RATE)))
    for channels in (MONO, STEREO):
        _measure_mixer(channels)


if __name__ == "__main__":
    main()
