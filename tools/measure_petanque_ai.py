"""The petanque AI's search, measured: what a throw looked ahead costs, how much each level looks
ahead and thinks, how long a tick takes while it thinks, and how often each level wins: MCTS
(easy) and MINIMAX (medium and hard), against each other and against the simple NPC, in all and
apart by which of the two opens the match (throws first in the first round).

Run from the repository root: python -m tools.measure_petanque_ai (5 to 10 minutes, depending on the PC)
"""

import math
import time
from collections.abc import Callable
from functools import partial

from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.petanque.ai import THINK_STEPS, PetanqueAI, Thinking
from party.minigames.petanque.mcts import MctsPlanner
from party.minigames.petanque.net import NET_INVERSE
from party.minigames.petanque.search import (
    HARD_DEPTH,
    MEDIUM_DEPTH,
    LookAhead,
    MinimaxPlanner,
    throws,
)
from party.minigames.petanque.simulation import FIRST_STARTER, JACK_SPOTS, PetanqueSimulation, Table
from party.minigames.petanque.state import PetanqueState

REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_US: int = 1_000
NS_PER_MS: int = 1_000_000
PERCENTILE: float = 0.99  # the tick time 99 ticks in 100 stay under
# A name, and what makes its planner (None: the simple NPC).
type Level = tuple[str, Callable[[], MinimaxPlanner | MctsPlanner] | None]
NPC: Level = ("NPC simples", None)
EASY: Level = ("fácil", partial(MctsPlanner, inverse=NET_INVERSE))
MEDIUM: Level = ("médio", partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE))
HARD: Level = ("difícil", partial(MinimaxPlanner, HARD_DEPTH, inverse=NET_INVERSE))
PAIRINGS: tuple[tuple[Level, Level], ...] = (
    (EASY, NPC), (MEDIUM, NPC), (MEDIUM, EASY), (HARD, NPC), (HARD, EASY), (HARD, MEDIUM),
)


class CountingPlanner:
    """A planner that searches, and writes down, for each plan, the steps it took (ticks of
    thinking, at THINK_STEPS a tick) and the throws it looked ahead."""

    __slots__ = ("_planner", "steps", "throws")

    def __init__(self, planner: MinimaxPlanner | MctsPlanner) -> None:
        self._planner: MinimaxPlanner | MctsPlanner = planner
        self.steps: list[int] = []
        self.throws: list[int] = []

    def plan(self, state: PetanqueState) -> Thinking:
        cost = self._planner.cost
        thinking = self._planner.plan(state)
        steps = 0
        while True:
            try:
                next(thinking)
            except StopIteration as done:
                self.steps.append(steps)
                self.throws.append(self._planner.cost - cost)
                return done.value
            steps += 1
            yield


def _throw_us() -> float:
    """Microseconds per throw looked ahead, the fastest of REPEATS runs over the first table's throws."""
    look = LookAhead()
    state = PetanqueSimulation().initial_state()
    table = Table(state.jack, state.balls, state.thrower, state.aim, state.balls_left, state.thrower)
    options = throws(table)
    best = math.inf
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for throw in options:
            for _ in look.throw(table, throw):
                pass
        best = min(best, (time.perf_counter_ns() - started) / len(options) / NS_PER_US)
    return best


def _match(seats: tuple[Level, Level], spots: int) -> tuple[Outcome, list[CountingPlanner | None], list[int]]:
    """A match with the jack's spots starting at number `spots`: its outcome, each seat's planner
    (None for the NPC), and how long each tick took, in nanoseconds."""
    planners = [None if make is None else CountingPlanner(make()) for _, make in seats]
    controllers = tuple(PetanqueAI(seat, planner) for seat, planner in enumerate(planners))
    jack_spots = JACK_SPOTS[spots:] + JACK_SPOTS[:spots]
    loop = GameLoop(PetanqueSimulation(jack_spots=jack_spots), controllers, FixedStep())
    ticks: list[int] = []
    while loop.current.outcome is Outcome.PLAYING:
        started = time.perf_counter_ns()
        loop.advance(TICK_NS)
        ticks.append(time.perf_counter_ns() - started)
    return loop.current.outcome, planners, ticks


def main() -> None:
    print(f"one throw looked ahead: {_throw_us():.0f} us (fastest of {REPEATS})")
    plans: dict[str, list[CountingPlanner]] = {EASY[0]: [], MEDIUM[0]: [], HARD[0]: []}
    for first, second in PAIRINGS:
        wins = [0, 0]
        opening = [0, 0]  # the first level's wins when it opens the match, and when the second does
        ticks: list[int] = []
        for spots in range(len(JACK_SPOTS)):  # the game has no chance in it: the spots' order makes the matches differ
            for seats in ((first, second), (second, first)):  # each level on each seat
                outcome, planners, match_ticks = _match(seats, spots)
                winner = seats[0] if outcome is Outcome.SEAT_0_WON else seats[1]
                wins[0 if winner is first else 1] += 1
                opening[0 if seats[FIRST_STARTER] is first else 1] += winner is first
                for (name, _), planner in zip(seats, planners, strict=True):
                    if planner is not None:
                        plans[name].append(planner)
                ticks.extend(match_ticks)
        ticks.sort()
        each = len(JACK_SPOTS)  # matches each level opens
        print(f"{first[0]} against {second[0]}: {wins[0]}-{wins[1]} in {sum(wins)} matches "
              f"({opening[0]}-{each - opening[0]} when {first[0]} opens, "
              f"{opening[1]}-{each - opening[1]} when {second[0]} opens); tick "
              f"{ticks[int(len(ticks) * PERCENTILE)] / NS_PER_MS:.1f} ms at the 99th percentile, "
              f"{ticks[-1] / NS_PER_MS:.1f} ms at most")
    for name, planners in plans.items():
        steps = [step for planner in planners for step in planner.steps]
        looked = [count for planner in planners for count in planner.throws]
        mean_seconds = sum(steps) / len(steps) / THINK_STEPS / TICK_RATE
        print(f"{name}: {sum(looked) / len(looked):.0f} throws looked ahead a plan ({max(looked)} at most), "
              f"thinking {mean_seconds:.2f} s on average and {max(steps) / THINK_STEPS / TICK_RATE:.2f} s "
              f"at most, over {len(looked)} plans")


if __name__ == "__main__":
    main()
