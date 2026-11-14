"""The pygame side of the game loop: window, events, frame time and drawing."""

import time
from typing import Any

import pygame

from party.core.hud import Hud
from party.core.keyboard import DEBUG_KEY, QUIT_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState

WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate


def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def handle_event(
    event: pygame.event.Event, loop: GameLoop[Any], keyboard: KeyboardController, renderer: HockeyRenderer
) -> bool:
    """React to one window event; returns False when the player asked to quit. F3 switches the
    debug drawing on this PC only, so it never becomes a command (ADR 0016)."""
    if event.type == pygame.QUIT:
        return False
    if event.type == pygame.KEYDOWN:
        if event.key == QUIT_KEY:
            return False
        if event.key == DEBUG_KEY:
            renderer.debug = not renderer.debug
        else:
            keyboard.press(event.key)
    elif event.type == pygame.KEYUP:
        keyboard.release(event.key)
    elif event.type == pygame.WINDOWFOCUSLOST:
        loop.pause()
        keyboard.let_go()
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
        keyboard = KeyboardController()
        loop = hockey_against_ai(keyboard)
        renderer = HockeyRenderer()
        hud = Hud()
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        running = True
        while running:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                if not handle_event(event, loop, keyboard, renderer):
                    running = False
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            renderer.draw(screen, loop.previous, loop.current, loop.alpha)
            hud.draw(screen, loop.current)  # over the minigame: the score, and who won at the end
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(MAX_FPS)
            if max_ns is not None and now - started >= max_ns:
                running = False
        return loop.current.tick
    finally:
        pygame.quit()
