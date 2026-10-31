"""The pygame side of the game loop: window, events, frame time and drawing."""

import time
from typing import Any

import pygame

from party.core.commands import Command
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState

WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate


class IdleController:
    """Gives no commands. Stands in for both players until the keyboard and AI controllers exist."""

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []


def handle_event(event: pygame.event.Event, loop: GameLoop[Any]) -> bool:
    """React to one window event; returns False when the player asked to quit."""
    if event.type == pygame.QUIT:
        return False
    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
        return False
    if event.type == pygame.WINDOWFOCUSLOST:
        loop.pause()
    elif event.type == pygame.WINDOWFOCUSGAINED:
        loop.resume()
    return True


def run(max_seconds: float | None = None) -> int:
    """Open the window and play until it is closed, Esc is pressed or `max_seconds` pass.
    Returns the last tick simulated."""
    pygame.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        loop = GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())
        renderer = HockeyRenderer()
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        running = True
        while running:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                if not handle_event(event, loop):
                    running = False
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            renderer.draw(screen, loop.previous, loop.current, loop.alpha)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(MAX_FPS)
            if max_ns is not None and now - started >= max_ns:
                running = False
        return loop.current.tick
    finally:
        pygame.quit()
