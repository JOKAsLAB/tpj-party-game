"""Cost of one tick and one frame drawn in the Pinta and the petanque, the AI against the AI, over
whole matches: the Pinta's and the petanque's lines of the README's Measurements.

Method. A tick: a whole match, played to its end with one advance per tick, as at 60 FPS, REPEATS
times; each repeat gives the mean tick of its match, and the fastest repeat counts, the one least
disturbed by the rest of the PC, with the median beside it. A whole match, and not N ticks, because
the petanque's cost changes with the phase of the turn (aiming, flying, rolling). A frame: another
whole match, DRAW_REPEATS times, drawing every tick off-screen (the minigame and the HUD over it, no
window, no flip) and timing only the drawing; the fastest repeat's mean, and its frame at the 99th
percentile. The Pinta plays the arena of PAINT_SEED; the petanque, two simple NPCs (no search: the
levels' cost is tools.measure_petanque_ai's). The hockey stays in tools.measure_tick, unchanged,
so its series stays comparable.

Run from the repository root: python -m tools.measure_minigames
"""

import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from party.app import WINDOW_SIZE
from party.core.hud import Hud
from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.paint.ai import PaintAI
from party.minigames.paint.renderer import PaintRenderer
from party.minigames.paint.simulation import PaintSimulation
from party.minigames.petanque.ai import PetanqueAI
from party.minigames.petanque.renderer import PetanqueRenderer
from party.minigames.petanque.simulation import PetanqueSimulation
from party.screens.match import MatchRenderer

PAINT_SEED: int = 5  # an arena with 6 blocks, the one tools.measure_paint_network measures
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
DRAW_REPEATS: int = 3  # a drawn match takes longer: fewer repeats
MAX_MATCH_TICKS: int = 20 * 60 * TICK_RATE  # 20 minutes of play: a match this long would never end
SLOW_FRAME_PERCENTILE: int = 99  # the frame slower than 99% of the others
FRAME_BUDGET_NS: int = TICK_NS  # at 60 FPS a frame lasts one tick
NS_PER_US: int = 1_000


@dataclass(frozen=True, slots=True)
class Measured:
    """One minigame as this script plays it: its name, a new match, and a new renderer for it."""

    name: str
    match: Callable[[], GameLoop[Any]]
    renderer: Callable[[], MatchRenderer[Any]]


def _paint_match() -> GameLoop[Any]:
    """The Pinta, the AI against the AI, in the arena of PAINT_SEED. It ends on time."""
    return GameLoop(PaintSimulation(PAINT_SEED), (PaintAI(0), PaintAI(1)), FixedStep())


def _petanque_match() -> GameLoop[Any]:
    """The petanque, the simple NPC against itself. It ends when a seat reaches the points to win."""
    return GameLoop(PetanqueSimulation(), (PetanqueAI(0), PetanqueAI(1)), FixedStep())


MINIGAMES: tuple[Measured, ...] = (
    Measured(f"Pinta, seed {PAINT_SEED}, the AI against the AI", _paint_match, PaintRenderer),
    Measured("petanque, the simple NPC against itself", _petanque_match, PetanqueRenderer),
)


def _check_length(ticks: int) -> None:
    if ticks > MAX_MATCH_TICKS:
        raise RuntimeError(f"no end after {MAX_MATCH_TICKS} ticks: the match would never end")


def _tick_us(match: Callable[[], GameLoop[Any]]) -> tuple[list[float], int]:
    """The mean microseconds per tick of each repeat, a whole match each, and the ticks a match lasts.
    The check for the end runs inside the timing: about 50 ns a tick, measured, 0.1% of the cheapest."""
    results: list[float] = []
    lengths: set[int] = set()
    ticks = 0
    for _ in range(REPEATS):
        loop = match()
        ticks = 0
        started = time.perf_counter_ns()
        while loop.current.outcome == Outcome.PLAYING:
            loop.advance(TICK_NS)
            ticks += 1
            _check_length(ticks)
        results.append((time.perf_counter_ns() - started) / ticks / NS_PER_US)
        lengths.add(ticks)
    if len(lengths) > 1:
        raise RuntimeError(f"the repeats lasted {sorted(lengths)} ticks: the same match should repeat")
    return results, ticks


def _draw_us(minigame: Measured) -> list[float]:
    """Microseconds to draw each frame of a whole match, the minigame and the HUD over it, on an
    off-screen surface; only the drawing is timed, not the ticks between the frames."""
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = minigame.renderer()
    hud = Hud()
    loop = minigame.match()
    frames: list[float] = []
    while loop.current.outcome == Outcome.PLAYING:
        loop.advance(TICK_NS)
        started = time.perf_counter_ns()
        renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        hud.draw(surface, loop.current)
        frames.append((time.perf_counter_ns() - started) / NS_PER_US)
        _check_length(len(frames))
    return frames


def _fastest_draw(minigame: Measured) -> list[float]:
    """The frames of the repeat with the fastest mean."""
    pygame.init()
    try:
        return min((_draw_us(minigame) for _ in range(DRAW_REPEATS)), key=statistics.mean)
    finally:
        pygame.quit()


def main() -> None:
    for minigame in MINIGAMES:
        ticks, length = _tick_us(minigame.match)
        frames = _fastest_draw(minigame)
        fastest = min(ticks)
        slow = statistics.quantiles(frames, n=100)[SLOW_FRAME_PERCENTILE - 1]
        print(f"{minigame.name}: {length} ticks a match")
        print(f"  tick: {fastest:.1f} us fastest, {statistics.median(ticks):.1f} us median "
              f"({REPEATS} whole matches, the mean of each), "
              f"{fastest * NS_PER_US / FRAME_BUDGET_NS:.2%} of the 60 FPS frame")
        print(f"  draw: {statistics.mean(frames):.1f} us per frame, {slow:.1f} us at the "
              f"{SLOW_FRAME_PERCENTILE}th percentile (the fastest of {DRAW_REPEATS} whole matches, "
              f"off-screen, with the HUD)")


if __name__ == "__main__":
    main()
