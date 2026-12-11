"""Cost of one hockey tick and one frame drawn: time, where the time goes, and memory.

Run from the repository root: python -m tools.measure_tick
"""

import cProfile
import pstats
import statistics
import time
import tracemalloc
from array import array

import pygame

from party.app import WINDOW_SIZE
from party.core.hud import Hud
from party.core.keyboard import KeyboardController
from party.core.loop import TICK_NS, GameLoop
from party.matches import hockey_against_ai
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState

TICKS: int = 10_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
FRAMES: int = 2_000
PROFILE_LINES: int = 8
FRAME_BUDGET_NS: int = TICK_NS  # at 60 FPS a frame lasts one tick
NS_PER_US: int = 1_000
BYTES_PER_KIB: int = 1024


def _loop() -> GameLoop[HockeyState]:
    """The match the game runs, with nobody at the keys."""
    return hockey_against_ai(KeyboardController())


def _tick_us() -> list[float]:
    """Microseconds per tick in each repeat; one advance per tick, as at 60 FPS."""
    results: list[float] = []
    for _ in range(REPEATS):
        loop = _loop()
        started = time.perf_counter_ns()
        for _ in range(TICKS):
            loop.advance(TICK_NS)
        results.append((time.perf_counter_ns() - started) / TICKS / NS_PER_US)
    return results


def _memory() -> tuple[float, float]:
    """Bytes alive at the busiest moment of a tick, above what was alive before it (the
    temporary objects), and bytes still held after all the ticks (a leak would grow this).
    The peaks go into an array made before tracing starts: a growing list would be measured too."""
    loop = _loop()
    loop.advance(TICK_NS)
    peaks = array("q", bytes(TICKS * array("q").itemsize))
    tracemalloc.start()
    start_bytes, _ = tracemalloc.get_traced_memory()
    for i in range(TICKS):
        before, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        loop.advance(TICK_NS)
        _, peak = tracemalloc.get_traced_memory()
        peaks[i] = peak - before
    end_bytes, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return statistics.median(peaks), end_bytes - start_bytes


def _profile() -> None:
    loop = _loop()
    profiler = cProfile.Profile()
    profiler.enable()
    for _ in range(TICKS):
        loop.advance(TICK_NS)
    profiler.disable()
    pstats.Stats(profiler).sort_stats("tottime").print_stats(PROFILE_LINES)


def _draw_us() -> float:
    """Microseconds to draw one frame, the minigame and the HUD over it, on an off-screen surface
    (no window, no flip)."""
    pygame.init()
    try:
        surface = pygame.Surface(WINDOW_SIZE)
        renderer = HockeyRenderer()
        hud = Hud()
        loop = _loop()
        loop.advance(2 * TICK_NS)
        started = time.perf_counter_ns()
        for _ in range(FRAMES):
            renderer.draw(surface, loop.previous, loop.current, loop.alpha)
            hud.draw(surface, loop.current)
        return (time.perf_counter_ns() - started) / FRAMES / NS_PER_US
    finally:
        pygame.quit()


def main() -> None:
    ticks = _tick_us()
    temporary, retained = _memory()
    draw = _draw_us()
    fastest = min(ticks)
    print(f"tick: {fastest:.1f} us fastest, {statistics.median(ticks):.1f} us median "
          f"({REPEATS} x {TICKS} ticks)")
    print(f"tick share of the 60 FPS frame budget: {fastest * NS_PER_US / FRAME_BUDGET_NS:.2%}")
    print(f"temporary memory per tick: {temporary:.0f} bytes (median peak above the start)")
    print(f"memory held after {TICKS} ticks: {retained / BYTES_PER_KIB:.1f} KiB")
    print(f"draw: {draw:.1f} us per frame, off-screen ({FRAMES} frames)")
    print()
    _profile()


if __name__ == "__main__":
    main()
