"""The pygame side of the game: the window, its events, the frame time and the flow's screens."""

import time
from collections.abc import Sequence

import pygame

from party.core.flow import Flow, FlowEvent, ScreenId
from party.core.hud import Hud
from party.core.keyboard import DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.screens import (
    MainMenuScreen,
    MatchOverScreen,
    MenuItem,
    MenuScreen,
    PauseScreen,
    PlayingScreen,
    Screen,
)

WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate


def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def build_flow(playing: PlayingScreen[HockeyState]) -> Flow[Screen]:
    """One object per state of the DFA (P5 pp.20-24). The choices are the ones M1 has, the hockey
    against the AI; the network's screens come in with #18 and #19."""
    return Flow({
        ScreenId.MAIN_MENU: MainMenuScreen(),
        ScreenId.CHOOSE_MINIGAME: MenuScreen("ESCOLHE O MINIJOGO", (MenuItem("Hóquei", FlowEvent.PICKED),)),
        ScreenId.CHOOSE_MODE: MenuScreen(
            "ESCOLHE O MODO", (MenuItem("Contra a IA", FlowEvent.VS_AI, playing.new_match),)
        ),
        ScreenId.PLAYING: playing,
        ScreenId.PAUSED: PauseScreen(playing),
        ScreenId.MATCH_OVER: MatchOverScreen(playing, playing.new_match),
        ScreenId.EXIT: Screen(),  # terminal: nothing to do, and the window closes
    })


def switch_debug(event: pygame.event.Event, renderer: HockeyRenderer) -> bool:
    """F3 is the game's, not a screen's: going down, it switches the debug drawing on this PC only,
    on any screen, the pause too. Neither its press nor its release reaches the flow, so it is
    never a symbol of it nor a command (ADR 0016, ADR 0024). Returns True when it took the event."""
    if event.type not in (pygame.KEYDOWN, pygame.KEYUP) or event.key != DEBUG_KEY:
        return False
    if event.type == pygame.KEYDOWN:
        renderer.debug = not renderer.debug
    return True


def handle_event(event: pygame.event.Event, flow: Flow[Screen]) -> None:
    """Hand one window event to the flow. Closing the window and losing focus are input symbols of
    their own; a key goes to the screen that is on, which says what it means there (State, P4
    pp.20-22)."""
    if event.type == pygame.QUIT:
        flow.fire(FlowEvent.QUIT)
    elif event.type == pygame.WINDOWFOCUSLOST:
        flow.fire(FlowEvent.FOCUS_LOST)
    elif event.type == pygame.KEYDOWN:
        meaning = flow.screen.key_down(event.key)
        if meaning is not None:
            flow.fire(meaning)
    elif event.type == pygame.KEYUP:
        flow.screen.key_up(event.key)


def update_screen(flow: Flow[Screen], frame_ns: int) -> None:
    """One frame of real time for the screen that is on, after the frame's events, as in the tick
    of P5 p.23: the transitions first, then the screen they left on works. What that screen says
    happened (the match ended, for one) moves the flow too."""
    meaning = flow.screen.update(frame_ns)
    if meaning is not None:
        flow.fire(meaning)


def run(max_seconds: float | None = None, keys: Sequence[int] = ()) -> int:
    """Open the window on the main menu and run until the flow reaches EXIT or `max_seconds` pass.
    `keys` are pressed and released, in order, before the first frame: the smoke test goes into a
    match with them. Returns the last tick of the match being played, 0 if none was started."""
    pygame.init()
    try:
        window = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        renderer = HockeyRenderer()  # F3 switches its debug drawing, whatever screen is on
        playing = PlayingScreen(KeyboardController(), hockey_against_ai, renderer, Hud())
        flow = build_flow(playing)
        for key in keys:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        while not flow.finished:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                if not switch_debug(event, renderer):
                    handle_event(event, flow)
            now = time.perf_counter_ns()
            update_screen(flow, now - last)  # the match advances only on its own screen
            last = now
            flow.screen.draw(window)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(MAX_FPS)
            if max_ns is not None and now - started >= max_ns:
                break
        return 0 if playing.match is None else playing.match.current.tick
    finally:
        pygame.quit()
