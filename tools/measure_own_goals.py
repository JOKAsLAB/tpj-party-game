"""Own goals, goals and cost of the hockey AI on the real match, against a random player.

Run from the repository root: python -m tools.measure_own_goals
The AI of an older commit, for the numbers before a change: python -m tools.measure_own_goals --rev 913b664
"""

import argparse
import random
import subprocess
import time
import types
from collections.abc import Callable
from typing import Protocol

from party.core.commands import Command, PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.core.state import Outcome
from party.minigames.hockey.ai import HockeyAI, Mode
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_RADIUS,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    SERVE_INSET,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from tests.test_hockey_ai import RallySimulation, RandomPlayer, Rival

AI_PATH: str = "party/minigames/hockey/ai.py"  # as git names it, from the repository root
SEEDS: int = 20
RALLIES: int = 60  # per seat and seed, as many as the test runs with its one seed
RALLY_TICKS: int = 3 * TICK_RATE  # long enough to clear the puck, or to put it in
SLIDE_SPEED_X: tuple[float, float] = (20.0, 140.0)  # towards the AI's goal, slower than a shot
SLIDE_SPEED_Y: tuple[float, float] = (-100.0, 100.0)
MATCHES: int = 20
MATCH_TICKS: int = 10_000  # of play: a new match starts whenever one ends
COST_TICKS: int = 7_200  # the states recorded for the cost, two minutes of a match
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
DT: float = 1 / TICK_RATE
NS_PER_US: int = 1_000


class AI(Protocol):
    """What the tool needs from a HockeyAI, of this tree or of an older commit."""

    @property
    def mode(self) -> Mode: ...

    def poll(self, tick: int, state: HockeyState) -> list[Command]: ...


type MakeAI = Callable[[int], AI]  # builds the AI for a seat
type Start = Callable[[int, random.Random], PuckState]  # where a rally puts the puck, for a seat


def _ai_class(rev: str | None) -> MakeAI:
    """The HockeyAI of the working tree, or of commit `rev`: its ai.py read with git show and run as
    a module of its own, beside this one. Nothing in the repository changes."""
    if rev is None:
        return HockeyAI
    source = subprocess.run(
        ["git", "show", f"{rev}:{AI_PATH}"], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    module = types.ModuleType(f"hockey_ai_at_{rev}")
    exec(compile(source, f"{rev}:{AI_PATH}", "exec"), module.__dict__)
    return module.HockeyAI


def _guard_x(seat: int) -> float:
    return PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET


def _clear_of_paddle(seat: int, x: float, y: float) -> bool:
    """Whether a puck at (x, y) is clear of the AI's paddle waiting on its spot."""
    return (x - _guard_x(seat)) ** 2 + (y - ARENA_HEIGHT / 2) ** 2 > (PUCK_RADIUS + PADDLE_RADIUS) ** 2


def _behind_the_guard_line(seat: int, rng: random.Random) -> tuple[float, float]:
    """A spot between the AI's guard line and its goal line, clear of its paddle."""
    low, high = (PUCK_RADIUS, _guard_x(0)) if seat == 0 else (_guard_x(1), ARENA_WIDTH - PUCK_RADIUS)
    while True:
        x, y = rng.uniform(low, high), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if _clear_of_paddle(seat, x, y):
            return x, y


def _at_rest_behind(seat: int, rng: random.Random) -> PuckState:
    return PuckState(*_behind_the_guard_line(seat, rng), 0.0, 0.0)


def _at_rest_in_its_half(seat: int, rng: random.Random) -> PuckState:
    low, high = (PUCK_RADIUS, ARENA_WIDTH / 2) if seat == 0 else (ARENA_WIDTH / 2, ARENA_WIDTH - PUCK_RADIUS)
    while True:
        x, y = rng.uniform(low, high), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if _clear_of_paddle(seat, x, y):
            return PuckState(x, y, 0.0, 0.0)


def _sliding_behind(seat: int, rng: random.Random) -> PuckState:
    """Behind the guard line, already sliding at the AI's goal, slower than a shot: the AI attacks
    it instead of waiting for it on the line."""
    x, y = _behind_the_guard_line(seat, rng)
    towards_goal = -1.0 if seat == 0 else 1.0
    return PuckState(x, y, towards_goal * rng.uniform(*SLIDE_SPEED_X), rng.uniform(*SLIDE_SPEED_Y))


STARTS: tuple[tuple[str, Start], ...] = (
    ("puck at rest between the guard line and the goal", _at_rest_behind),
    ("puck at rest anywhere in the AI's half", _at_rest_in_its_half),
    ("puck sliding at the goal, from behind the guard line", _sliding_behind),
)


def _rally(make_ai: MakeAI, seat: int, puck: PuckState, rival: Rival) -> tuple[int | None, int | None]:
    """One rally of RALLY_TICKS at most; the seat that scored, or None, and the last hitter."""
    game = RallySimulation()
    game.place_puck(puck)
    ai, intents = make_ai(seat), (PlayerIntent(), PlayerIntent())
    state = game.initial_state()
    for tick in range(1, RALLY_TICKS + 1):
        for command in ai.poll(tick, state):
            command.execute(intents[seat])
        rival(tick, intents[1 - seat])
        score_before = state.score
        state = game.update(tick, intents, DT)
        if state.events & HockeyEvent.GOAL:
            return (0 if state.score[0] > score_before[0] else 1), game.last_hitter
    return None, game.last_hitter


def _own_goals(make_ai: MakeAI, start: Start, first_seed: int) -> int:
    """Own goals in SEEDS x RALLIES rallies per seat, from `first_seed` on. The starts come from
    the seed, and each random player from a seed of its own, so any AI plays the same rallies: a
    rally that ends sooner does not shift the ones after it."""
    own_goals = 0
    for seed in range(first_seed, first_seed + SEEDS):
        rng = random.Random(seed)
        for seat in range(PLAYERS):
            for _ in range(RALLIES):
                puck, rival = start(seat, rng), RandomPlayer(random.Random(rng.getrandbits(32)))
                scored, last_hitter = _rally(make_ai, seat, puck, rival)
                if scored == 1 - seat and last_hitter == seat:
                    own_goals += 1
    return own_goals


def _stands_still(_tick: int, _intent: PlayerIntent) -> None:
    """A rival that never touches its stick."""


def _serve_goals(make_ai: MakeAI) -> int:
    """Goals from the serve spot, one rally per seat, against a rival standing still."""
    goals = 0
    for seat in range(PLAYERS):
        x = SERVE_INSET if seat == 0 else ARENA_WIDTH - SERVE_INSET
        scored, _ = _rally(make_ai, seat, PuckState(x, ARENA_HEIGHT / 2, 0.0, 0.0), _stands_still)
        goals += scored == seat
    return goals


def _matches(make_ai: MakeAI, first_seed: int) -> tuple[int, int, int, list[HockeyState]]:
    """MATCHES runs of MATCH_TICKS ticks of play, the AI in the right seat, as in the game, against
    a random player; a new match whenever one ends. The random player moves the same on every run,
    whatever the AI does. The AI's goals, its own goals, the random player's other goals, and the
    first COST_TICKS states, for the cost."""
    seat, goals, own_goals, conceded = 1, 0, 0, 0
    recorded: list[HockeyState] = []
    for seed in range(first_seed, first_seed + MATCHES):
        game, ai, rival = RallySimulation(), make_ai(seat), RandomPlayer(random.Random(seed))
        intents = (PlayerIntent(), PlayerIntent())
        state = game.initial_state()
        for tick in range(1, MATCH_TICKS + 1):
            if len(recorded) < COST_TICKS:
                recorded.append(state)
            for command in ai.poll(tick, state):
                command.execute(intents[seat])
            rival(tick, intents[1 - seat])
            score_before = state.score
            state = game.update(tick, intents, DT)
            if state.events & HockeyEvent.GOAL:
                if state.score[seat] > score_before[seat]:
                    goals += 1
                elif game.last_hitter == seat:
                    own_goals += 1
                else:
                    conceded += 1
            if state.outcome is not Outcome.PLAYING:
                game, ai = RallySimulation(), make_ai(seat)
                intents = (PlayerIntent(), PlayerIntent())
                state = game.initial_state()
    return goals, own_goals, conceded, recorded


def _cost_us(make_ai: MakeAI, states: list[HockeyState]) -> tuple[float, float]:
    """Microseconds per poll over the recorded states, on average and on the ticks spent
    attacking; the fastest of REPEATS runs, each with a new AI, so each sees the same states in
    the same order. The timer's own cost, well under a microsecond, is included."""
    best_all, best_attack = float("inf"), float("inf")
    for _ in range(REPEATS):
        ai = make_ai(1)
        total = attack = 0
        attack_ticks = 0
        for tick, state in enumerate(states, start=1):
            started = time.perf_counter_ns()
            ai.poll(tick, state)
            spent = time.perf_counter_ns() - started
            total += spent
            if ai.mode.value == Mode.ATTACK.value:  # an older commit's ai.py has a Mode of its own
                attack += spent
                attack_ticks += 1
        best_all = min(best_all, total / len(states) / NS_PER_US)
        best_attack = min(best_attack, attack / max(attack_ticks, 1) / NS_PER_US)
    return best_all, best_attack


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", help="measure the AI of this commit instead of the working tree")
    parser.add_argument(
        "--first-seed", type=int, default=0,
        help="seeds from this one on; 0 gives the seeds the AI was tuned on, 20 a set it never saw",
    )
    arguments = parser.parse_args()
    rev, first_seed = arguments.rev, arguments.first_seed
    make_ai = _ai_class(rev)
    print(f"AI: {'commit ' + rev if rev else 'working tree'}; seeds {first_seed} to {first_seed + SEEDS - 1}")
    print(f"rallies of {RALLY_TICKS // TICK_RATE} s against a random player, "
          f"{SEEDS} seeds x {RALLIES} rallies x {PLAYERS} seats:")
    for name, start in STARTS:
        print(f"  {name}: {_own_goals(make_ai, start, first_seed)} own goals")
    print(f"from the serve spot against a rival standing still: {_serve_goals(make_ai)} goals in {PLAYERS}")
    goals, own_goals, conceded, states = _matches(make_ai, first_seed)
    print(f"{MATCHES} x {MATCH_TICKS} ticks of play against a random player: "
          f"AI {goals} goals, {own_goals} own goals; random player {conceded} goals")
    average, attacking = _cost_us(make_ai, states)
    print(f"cost per poll, best of {REPEATS} over {len(states)} states: "
          f"{average:.1f} us on average, {attacking:.1f} us attacking")


if __name__ == "__main__":
    main()
