"""How often and how evenly a frame reaches a real window, with and without vsync, while the three
minigames play the AI against the AI: the vsync line of the README's Measurements.

Method. For each minigame and each mode, the game's window (WINDOW_SIZE) runs the frame of
party.app.run for WARMUP_SECONDS and then SECONDS: the events taken, the match advanced by the real
time of the frame, the minigame and the HUD drawn with the interpolation, the flip, then the cap of
the mode. The warm-up is left out, while the driver settles. The time between the ends of two
frames gives the frames per second, the median, the 1st and the 99th percentiles, the standard
deviation, which says how even the cadence is, and the share of frames longer than LATE_REFRESHES
refreshes of the screen, which with vsync are the refreshes missed; the CPU time of the process
over the real time gives the share of a core it used. Every mode runs RUNS times, one round of all
the minigames and modes after the other, so that a load on the PC for a while does not fall on a
single mode. It needs a real screen: with SDL_VIDEODRIVER=dummy the vsync is accepted and nothing
waits, so the numbers say nothing.

Run from the repository root: python -m tools.measure_vsync
"""

import statistics
import time
from dataclasses import dataclass

import pygame

from party.app import MAX_FPS, VSYNC_GUARD_FPS, WINDOW_SIZE
from party.core.hud import Hud
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from tools.measure_minigames import MINIGAMES, Measured

WARMUP_SECONDS: float = 1.0  # the first frames of a new window are left out
SECONDS: float = 5.0  # measured, after the warm-up
RUNS: int = 3  # rounds of every minigame and mode
LATE_REFRESHES: float = 1.5  # a frame longer than this stayed on the screen for two refreshes or more
NO_CAP: int = 0  # Clock.tick(0) waits for nothing
PERCENTILES: int = 100
LOW_PERCENTILE: int = 1  # the frame faster than all but 1% of the others
HIGH_PERCENTILE: int = 99  # the frame slower than 99% of the others
NS_PER_MS: int = 1_000_000
MS_PER_SECOND: int = 1_000


@dataclass(frozen=True, slots=True)
class Mode:
    """One way to pace the frames: whether the window asks for vsync, and the cap of Clock.tick."""

    name: str
    vsync: bool
    cap: int


MODES: tuple[Mode, ...] = (
    Mode(f"no vsync, Clock.tick({MAX_FPS}): before ADR 0059, now the fallback", False, MAX_FPS),
    Mode(f"vsync, Clock.tick({VSYNC_GUARD_FPS}): the game's since ADR 0059", True, VSYNC_GUARD_FPS),
    Mode("vsync, no cap", True, NO_CAP),
    Mode(f"vsync and Clock.tick({MAX_FPS}): the option left aside", True, MAX_FPS),
)


@dataclass(frozen=True, slots=True)
class Pacing:
    """What one mode gave: the milliseconds between the ends of two frames, the share of a core
    the process used, and whether the driver said the vsync was on."""

    frames_ms: list[float]
    cpu_share: float
    vsync_on: bool


def _hockey_match() -> GameLoop[HockeyState]:
    """The hockey, the AI against the AI. It ends when a seat reaches the goals to win."""
    return GameLoop(HockeySimulation(), (HockeyAI(seat=0), HockeyAI(seat=1)), FixedStep())


ALL_MINIGAMES: tuple[Measured, ...] = (
    Measured("hockey, the AI against the AI", _hockey_match, HockeyRenderer),
    *MINIGAMES,
)


def _pace(minigame: Measured, mode: Mode) -> Pacing:
    """Run the frame of party.app.run on a new window, in `mode`, and time the ends of the frames.
    A match that ends is replaced by a new one, so every frame draws a match being played."""
    pygame.display.init()
    try:
        window = pygame.display.set_mode(WINDOW_SIZE, vsync=int(mode.vsync))
        renderer = minigame.renderer()
        hud = Hud()
        clock = pygame.time.Clock()
        loop = minigame.match()
        ends: list[int] = []
        cpu_at_start = 0
        started = last = time.perf_counter_ns()
        warmup_ns = int(WARMUP_SECONDS * NANOSECONDS_PER_SECOND)
        total_ns = warmup_ns + int(SECONDS * NANOSECONDS_PER_SECOND)
        while not ends or ends[-1] - started < total_ns:
            pygame.event.pump()  # as the loop takes the events: the window keeps answering the system
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            if loop.current.outcome != Outcome.PLAYING:
                loop = minigame.match()
            renderer.draw(window, loop.previous, loop.current, loop.alpha)
            hud.draw(window, loop.current)
            pygame.display.flip()
            clock.tick(mode.cap)
            end = time.perf_counter_ns()
            if end - started >= warmup_ns:
                if not ends:
                    cpu_at_start = time.process_time_ns()
                ends.append(end)
        cpu_share = (time.process_time_ns() - cpu_at_start) / (ends[-1] - ends[0])
        frames_ms = [(after - before) / NS_PER_MS for before, after in zip(ends, ends[1:])]
        return Pacing(frames_ms, cpu_share, pygame.display.is_vsync())
    finally:
        pygame.display.quit()


def _report(mode: Mode, pacing: Pacing, refresh_ms: float) -> str:
    frames = pacing.frames_ms
    cuts = statistics.quantiles(frames, n=PERCENTILES)
    late = sum(frame > LATE_REFRESHES * refresh_ms for frame in frames) / len(frames)
    refused = ", the vsync refused" if mode.vsync and not pacing.vsync_on else ""
    return (f"    {MS_PER_SECOND / statistics.mean(frames):.1f} FPS, "
            f"{statistics.median(frames):.2f} ms median, {cuts[LOW_PERCENTILE - 1]:.2f} to "
            f"{cuts[HIGH_PERCENTILE - 1]:.2f} ms ({LOW_PERCENTILE}st to {HIGH_PERCENTILE}th percentile), "
            f"{statistics.pstdev(frames):.2f} ms standard deviation, "
            f"{late:.1%} longer than {LATE_REFRESHES} refreshes, {pacing.cpu_share:.0%} of a core{refused}")


def main() -> None:
    pygame.init()
    try:
        rates = pygame.display.get_desktop_refresh_rates()
        print(f"video driver {pygame.display.get_driver()}, displays at {rates} Hz")
        refresh_ms = MS_PER_SECOND / rates[0]  # the window opens on the first display
        runs: dict[tuple[str, str], list[Pacing]] = {}
        for _round in range(RUNS):
            for minigame in ALL_MINIGAMES:
                for mode in MODES:
                    runs.setdefault((minigame.name, mode.name), []).append(_pace(minigame, mode))
        for minigame in ALL_MINIGAMES:
            print(f"{minigame.name}:")
            for mode in MODES:
                print(f"  {mode.name}:")
                for pacing in runs[(minigame.name, mode.name)]:
                    print(_report(mode, pacing, refresh_ms))
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
