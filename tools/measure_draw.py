"""Cost of drawing the interface alone, one part at a time: a menu, the end of a match, the HUD
in its three looks and the hockey's arena. measure_tick draws the hockey and the HUD together,
where a change of a few microseconds in the interface hides in the cost of the arena. Each part
is timed twice in the same run: with no pictures, as before the images, and with the game's
(ADR 0060), where the menu has its background and the arena a spark.

Run from the repository root: python -m tools.measure_draw
"""

import time
from collections.abc import Callable
from dataclasses import replace

import pygame

from party.app import WINDOW_SIZE
from party.core.hud import Hud
from party.core.images import load_images
from party.core.services import Images, services
from party.core.state import Outcome
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import GOALS_TO_WIN, HockeySimulation
from party.minigames.hockey.state import HockeyEvent
from party.screens.match import END_INPUT_DELAY_NS, MatchOverScreen
from party.screens.menus import MainMenuScreen
from party.screens.screen import Screen

FRAMES: int = 2_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_US: int = 1_000

Draw = Callable[[pygame.Surface], None]


def _draw_us(draw: Draw) -> float:
    """Microseconds per call of `draw`, the fastest of the repeats, on an off-screen surface that is
    never shown, with no flip: the hidden window `main` opens only gives the pictures their pixel
    format. One call before the timing renders the text, as the first frame does."""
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


def _parts() -> dict[str, Draw]:
    """The parts to time, made anew for each images service: an arena that has drawn the hit once
    takes it as old and starts no spark. The arena draws a hit's state again and again at the same moment, so its spark stays
    on its first frame, always on, and never starts again."""
    start = HockeySimulation().initial_state()
    won = replace(start, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
    hit = replace(start, tick=start.tick + 1, events=HockeyEvent.PUCK_HIT_PADDLE)
    playing, in_room, over, arena = Hud(), Hud(local_seat=0), Hud(), HockeyRenderer()
    return {
        "main menu": MainMenuScreen().draw,
        "end of a match, options on": _match_over().draw,
        "HUD, score": lambda surface: playing.draw(surface, start),
        "HUD, score and TU": lambda surface: in_room.draw(surface, start),
        "HUD, score and result": lambda surface: over.draw(surface, won),
        "hockey arena, after a hit": lambda surface: arena.draw(surface, start, hit, 0.0),
    }


def main() -> None:
    pygame.init()
    try:
        pygame.display.set_mode(WINDOW_SIZE, pygame.HIDDEN)  # the pictures take the window's pixel format
        providers: dict[str, Images | None] = {"no pictures": None, "pictures": load_images()}
        for label, images in providers.items():
            services.provide_images(images)
            for name, draw in _parts().items():
                print(f"{name}, {label}: {_draw_us(draw):.1f} us per frame, off-screen (fastest of {REPEATS} x {FRAMES})")
    finally:
        services.provide_images(None)
        pygame.quit()


if __name__ == "__main__":
    main()
