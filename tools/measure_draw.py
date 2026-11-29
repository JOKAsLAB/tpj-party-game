"""Cost of drawing the interface alone, one part at a time: a menu, the end of a match and the
HUD in its three looks. measure_tick draws the hockey and the HUD together, where a change of a
few microseconds in the interface hides in the cost of the arena.

Run from the repository root: python -m tools.measure_draw
"""

import time
from collections.abc import Callable
from dataclasses import replace

import pygame

from party.app import WINDOW_SIZE
from party.core.hud import Hud
from party.core.state import Outcome
from party.minigames.hockey.simulation import GOALS_TO_WIN, HockeySimulation
from party.screens import END_INPUT_DELAY_NS, MainMenuScreen, MatchOverScreen, Screen

FRAMES: int = 2_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_US: int = 1_000

Draw = Callable[[pygame.Surface], None]


def _draw_us(draw: Draw) -> float:
    """Microseconds per call of `draw`, the fastest of the repeats, on an off-screen surface (no
    window, no flip). One call before the timing renders the text, as the first frame does."""
    surface = pygame.Surface(WINDOW_SIZE)
    draw(surface)
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for _ in range(FRAMES):
            draw(surface)
        results.append((time.perf_counter_ns() - started) / FRAMES / NS_PER_US)
    return min(results)


def _match_over() -> MatchOverScreen:
    """The end of a match with its options on, over a screen that draws nothing, so only the
    menu is timed."""
    screen = MatchOverScreen(Screen(), rematch=lambda: None)
    screen.enter()
    screen.update(END_INPUT_DELAY_NS)
    return screen


def main() -> None:
    pygame.init()
    try:
        start = HockeySimulation().initial_state()
        won = replace(start, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        playing, in_room, over = Hud(), Hud(local_seat=0), Hud()
        parts: dict[str, Draw] = {
            "main menu": MainMenuScreen().draw,
            "end of a match, options on": _match_over().draw,
            "HUD, score": lambda surface: playing.draw(surface, start),
            "HUD, score and TU": lambda surface: in_room.draw(surface, start),
            "HUD, score and result": lambda surface: over.draw(surface, won),
        }
        for name, draw in parts.items():
            print(f"{name}: {_draw_us(draw):.1f} us per frame, off-screen (fastest of {REPEATS} x {FRAMES})")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
