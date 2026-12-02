"""Entry point: `python -m party` plays (`--tap-to-charge` for two taps instead of holding the charge
key); `python -m party --smoke SECONDS` is the smoke test."""

import argparse
import math
import os
import sys
import time

import pygame

from party.app import run
from party.core.loop import TICK_NS, TICK_RATE

SMOKE_MIN_TICK_RATIO: float = 0.9  # the smoke test fails below 90% of the ticks the time is worth
SMOKE_RUNS: dict[str, tuple[int, ...]] = {  # each minigame, and the keys that go into its match from the menu
    "hockey": (pygame.K_RETURN,) * 3,  # Jogar, Hóquei, Contra a IA
    "paint": (pygame.K_RETURN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN),  # Jogar, Pinta a arena, Contra a IA
    # Jogar, Petanca, Contra a IA: fácil
    "petanque": (pygame.K_RETURN, pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN),
}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m party", description="Party game (TPJ).")
    parser.add_argument(
        "--smoke", type=float, metavar="SECONDS",
        help="for each minigame, go through the menu into a match, play it for SECONDS without a real "
        "window and check the loop kept time; then exit",
    )
    parser.add_argument(
        "--tap-to-charge", action="store_true",
        help="charge a shot with two taps of the charge key, one to start and one to shoot, instead of holding it",
    )
    args = parser.parse_args()
    smoke: float | None = args.smoke
    if smoke is None:
        run(tap_to_charge=args.tap_to_charge)
        return 0
    if not (math.isfinite(smoke) and smoke * TICK_RATE >= 1):
        parser.error(f"--smoke takes a finite number of seconds, one tick or more, got {smoke}")
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # read by SDL when pygame starts, in run()
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    expected = int(smoke * TICK_RATE)
    failed = 0
    for minigame, keys in SMOKE_RUNS.items():
        started = time.perf_counter_ns()
        ticks = run(max_seconds=smoke, keys=keys)
        most = (time.perf_counter_ns() - started) // TICK_NS  # never more game time than real time
        passed = expected * SMOKE_MIN_TICK_RATIO <= ticks <= most
        failed += not passed
        print(f"smoke test {minigame} {'passed' if passed else 'FAILED'}: {ticks} ticks in {smoke:g} s "
              f"(expected ~{expected}, at most {most})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
