"""Cost of loading the game's sounds when it starts: the sounds line of the README's Measurements.

Method. The game's mixer format (MIXER_RATE, 16-bit) on SDL's dummy driver, with no sound card:
the samples are the same, and the time is the PC's, not the card's. It opens twice: mono, which
the game asks for and the files hold, and stereo, which most cards give instead, so each file is
converted as it loads. For each, the whole MixerAudio, which loads every WAV file, is timed
REPEATS times, the fastest repeat counting, with the median beside it; then the memory the
sounds hold, counted from their samples.

Run from the repository root: python -m tools.measure_sounds
"""

import os
import statistics
import time
from pathlib import Path

import pygame

from party.core.mixer_audio import MIXER_BUFFER, MIXER_RATE, MIXER_SIZE, MONO, SOUNDS_DIR, MixerAudio, sound_file
from party.core.services import Sound

REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_MS: int = 1_000_000
BYTES_PER_KIB: int = 1024
STEREO: int = 2  # what most sound cards give, whatever the game asks for


def _build_ms() -> list[float]:
    """Milliseconds to make the whole audio service, in each repeat."""
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        MixerAudio()
        results.append((time.perf_counter_ns() - started) / NS_PER_MS)
    return results


def _held_bytes() -> int:
    """Bytes of samples the sounds hold, in the card's format."""
    sounds = [pygame.mixer.Sound(path) for path in _files()]
    return sum(len(sound.get_raw()) for sound in sounds)


def _files() -> list[Path]:
    return [SOUNDS_DIR / sound_file(sound) for sound in Sound]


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
        print(f"  memory held by the sounds: {_held_bytes() / BYTES_PER_KIB:.0f} KiB")
    finally:
        pygame.mixer.quit()


def main() -> None:
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    on_disk = sum(path.stat().st_size for path in _files())
    print(f"{len(Sound)} sounds, {on_disk / BYTES_PER_KIB:.0f} KiB of WAV files")
    for channels in (MONO, STEREO):
        _measure_mixer(channels)


if __name__ == "__main__":
    main()
