"""Entry point: `python -m party` plays; `python -m party --smoke SECONDS` is the smoke test."""

import argparse
import math
import os
import sys
import time

import pygame

from party.app import run
from party.core.loop import TICK_NS, TICK_RATE

SMOKE_MIN_TICK_RATIO: float = 0.9  # the smoke test fails below 90% of the ticks the time is worth
SMOKE_KEYS: tuple[int, ...] = (pygame.K_RETURN,) * 3  # Jogar, Hóquei, Contra a IA: into a match


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m party", description="Party game (TPJ).")
    parser.add_argument(
        "--smoke", type=float, metavar="SECONDS",
        help="go through the menu into a match, play it for SECONDS without a real window, "
        "check the loop kept time, and exit",
    )
    smoke: float | None = parser.parse_args().smoke
    if smoke is None:
        run()
        return 0
    if not (math.isfinite(smoke) and smoke * TICK_RATE >= 1):
        parser.error(f"--smoke takes a finite number of seconds, one tick or more, got {smoke}")
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # read by SDL when pygame starts, in run()
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    started = time.perf_counter_ns()
    ticks = run(max_seconds=smoke, keys=SMOKE_KEYS)
    most = (time.perf_counter_ns() - started) // TICK_NS  # never more game time than real time
    expected = int(smoke * TICK_RATE)
    passed = expected * SMOKE_MIN_TICK_RATIO <= ticks <= most
    print(f"smoke test {'passed' if passed else 'FAILED'}: {ticks} ticks in {smoke:g} s "
          f"(expected ~{expected}, at most {most})")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
