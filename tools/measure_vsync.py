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

The petanque plays twice: with two simple NPCs, which do not think ahead, and with the MCTS AI
against the simple NPC. A step of the MCTS AI's search takes 3.5 to 7 ms (ADR 0050), more than a
refresh at 240 Hz, so the frames that ran a step are also reported apart, with how long the
search took in them; and so are the frames that ran none, which tell the AI's delays from the PC's.

Run from the repository root: python -m tools.measure_vsync
"""

import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from party.app import MAX_FPS, VSYNC_GUARD_FPS, WINDOW_SIZE
from party.core.hud import Hud
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.core.state import Outcome
from party.matches import EASY_PLANNER
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.minigames.petanque.ai import PetanqueAI, Thinking, ThrowPlanner
from party.minigames.petanque.renderer import PetanqueRenderer
from party.minigames.petanque.simulation import PetanqueSimulation
from party.minigames.petanque.state import PetanqueState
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
    """What one mode gave: the milliseconds between the ends of two frames, the milliseconds each
    of those frames spent in the steps of an AI's search (0 in a frame that ran none), the share of
    a core the process used, and whether the driver said the vsync was on."""

    frames_ms: list[float]
    search_ms: list[float]
    cpu_share: float
    vsync_on: bool


class CountedPlanner:
    """The planner of the game's easy level (MCTS, ADR 0051 and 0066), timing every step of its search over
    all its matches, so a frame can say how long it searched. Each resume of the search counts, the
    last one included, since it works too before it gives the throw."""

    __slots__ = ("_planner", "search_ns")

    def __init__(self) -> None:
        self._planner: ThrowPlanner = EASY_PLANNER()
        self.search_ns: int = 0

    def plan(self, state: PetanqueState) -> Thinking:
        thinking = self._planner.plan(state)
        while True:
            started = time.perf_counter_ns()
            try:
                next(thinking)
            except StopIteration as done:
                return done.value
            finally:
                self.search_ns += time.perf_counter_ns() - started
            yield

    def thought(self) -> int:
        """The nanoseconds spent in the steps of the search so far."""
        return self.search_ns

    def match(self) -> GameLoop[PetanqueState]:
        """The petanque, the MCTS AI in seat 0 against the simple NPC. It ends when a seat reaches
        the points to win."""
        return GameLoop(PetanqueSimulation(), (PetanqueAI(0, self), PetanqueAI(1)), FixedStep())


def _hockey_match() -> GameLoop[HockeyState]:
    """The hockey, the AI against the AI. It ends when a seat reaches the goals to win."""
    return GameLoop(HockeySimulation(), (HockeyAI(seat=0), HockeyAI(seat=1)), FixedStep())


def _never_thinks() -> int:
    """The nanoseconds of search spent by AIs that do not look ahead: none."""
    return 0


MCTS_AI: CountedPlanner = CountedPlanner()
# Each minigame, and how many nanoseconds of search its AIs have spent so far.
ALL_MINIGAMES: tuple[tuple[Measured, Callable[[], int]], ...] = (
    (Measured("hockey, the AI against the AI", _hockey_match, HockeyRenderer), _never_thinks),
    *((minigame, _never_thinks) for minigame in MINIGAMES),
    (Measured("petanque, the MCTS AI against the simple NPC", MCTS_AI.match, PetanqueRenderer), MCTS_AI.thought),
)


def _pace(minigame: Measured, mode: Mode, thought: Callable[[], int]) -> Pacing:
    """Run the frame of party.app.run on a new window, in `mode`, and time the ends of the frames.
    A match that ends is replaced by a new one, so every frame draws a match being played.
    `thought` says how many nanoseconds of search the AIs have spent, so each frame knows its own."""
    pygame.display.init()
    try:
        window = pygame.display.set_mode(WINDOW_SIZE, vsync=int(mode.vsync))
        renderer = minigame.renderer()
        hud = Hud()
        clock = pygame.time.Clock()
        loop = minigame.match()
        ends: list[int] = []
        searched: list[int] = []  # the nanoseconds of search of each frame in `ends`
        cpu_at_start = 0
        started = last = time.perf_counter_ns()
        warmup_ns = int(WARMUP_SECONDS * NANOSECONDS_PER_SECOND)
        total_ns = warmup_ns + int(SECONDS * NANOSECONDS_PER_SECOND)
        while not ends or ends[-1] - started < total_ns:
            pygame.event.pump()  # as the loop takes the events: the window keeps answering the system
            now = time.perf_counter_ns()
            search_before = thought()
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
                searched.append(thought() - search_before)
        cpu_share = (time.process_time_ns() - cpu_at_start) / (ends[-1] - ends[0])
        frames_ms = [(after - before) / NS_PER_MS for before, after in zip(ends, ends[1:])]
        # The time between two ends is the later frame's, so its search is the later one's.
        search_ms = [search / NS_PER_MS for search in searched[1:]]
        return Pacing(frames_ms, search_ms, cpu_share, pygame.display.is_vsync())
    finally:
        pygame.display.quit()


def _late(frames: list[float], refresh_ms: float) -> float:
    """The share of `frames` longer than LATE_REFRESHES refreshes."""
    return sum(frame > LATE_REFRESHES * refresh_ms for frame in frames) / len(frames)


def _report(mode: Mode, pacing: Pacing, refresh_ms: float) -> str:
    frames = pacing.frames_ms
    cuts = statistics.quantiles(frames, n=PERCENTILES)
    refused = ", the vsync refused" if mode.vsync and not pacing.vsync_on else ""
    line = (f"    {MS_PER_SECOND / statistics.mean(frames):.1f} FPS, "
            f"{statistics.median(frames):.2f} ms median, {cuts[LOW_PERCENTILE - 1]:.2f} to "
            f"{cuts[HIGH_PERCENTILE - 1]:.2f} ms ({LOW_PERCENTILE}st to {HIGH_PERCENTILE}th percentile), "
            f"{statistics.pstdev(frames):.2f} ms standard deviation, "
            f"{_late(frames, refresh_ms):.1%} longer than {LATE_REFRESHES} refreshes, "
            f"{pacing.cpu_share:.0%} of a core{refused}")
    search = [ms for ms in pacing.search_ms if ms]
    if not search:
        return line
    thinking = [frame for frame, ms in zip(frames, pacing.search_ms) if ms]
    # The frames that ran no step, with whether the frame before them ran one.
    resting = [(frame, bool(ms_before)) for frame, ms, ms_before
               in zip(frames[1:], pacing.search_ms[1:], pacing.search_ms) if not ms]
    after_step = [frame for frame, ran_before in resting if ran_before]
    late_ms = LATE_REFRESHES * refresh_ms
    return (f"{line}\n      the {len(thinking)} frames that ran a step of search: "
            f"{statistics.median(thinking):.2f} ms median, {max(thinking):.2f} ms the longest, "
            f"{_late(thinking, refresh_ms):.1%} longer than {LATE_REFRESHES} refreshes; "
            f"the search in them {statistics.median(search):.2f} ms median, {max(search):.2f} ms the longest"
            f"\n      the {len(resting)} frames that ran none: "
            f"{sum(frame > late_ms for frame, _ in resting)} longer than {LATE_REFRESHES} refreshes, "
            f"{sum(frame > late_ms for frame in after_step)} of them among the {len(after_step)} "
            f"right after a frame that ran a step")


def main() -> None:
    pygame.init()
    try:
        rates = pygame.display.get_desktop_refresh_rates()
        print(f"video driver {pygame.display.get_driver()}, displays at {rates} Hz")
        refresh_ms = MS_PER_SECOND / rates[0]  # the window opens on the first display
        runs: dict[tuple[str, str], list[Pacing]] = {}
        for _round in range(RUNS):
            for minigame, thought in ALL_MINIGAMES:
                for mode in MODES:
                    runs.setdefault((minigame.name, mode.name), []).append(_pace(minigame, mode, thought))
        for minigame, _ in ALL_MINIGAMES:
            print(f"{minigame.name}:")
            for mode in MODES:
                print(f"  {mode.name}:")
                for pacing in runs[(minigame.name, mode.name)]:
                    print(_report(mode, pacing, refresh_ms))
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
