"""The pygame side of the game: the window, its events, the frame time and the flow's screens."""

import random
import time
from collections.abc import Callable, Sequence
from typing import Any

import pygame

from party.core.flow import Flow, FlowEvent, ScreenId
from party.core.hud import Hud
from party.core.keyboard import DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop, Simulation
from party.core.state import MinigameId, State
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.datagrams import open_port
from party.net.link import connect, open_listener
from party.net.lobby import MatchNumbers
from party.net.match import MATCH_NUMBERS
from party.net.remote_match import GuestMatch, HostMatch
from party.net.rooms import RoomAnnouncer, RoomFinder, open_announcer, open_finder
from party.net.session import Listener, RoomSession
from party.screens import (
    MINIGAME_NAMES,
    FindRoomScreen,
    HostRoomScreen,
    JoiningScreen,
    LobbyScreen,
    MainMenuScreen,
    MatchOverScreen,
    MenuItem,
    MenuScreen,
    PauseScreen,
    PlayingScreen,
    RoomMatch,
    RoomMatchOverScreen,
    RoomMatchScreen,
    RoomMenuScreen,
    Screen,
)

WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate


def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def match_in_room[S: State[Any]](
    make_simulation: Callable[[], Simulation[S]], session: RoomSession, number: int, keyboard: KeyboardController
) -> RoomMatch[S]:
    """A room's match, number `number` (ADR 0031): the host runs the minigame, with its keyboard on
    seat 0; the guest runs none, sends its keyboard's commands and draws the host's states, from the
    tick-0 state, the same on both PCs. `make_simulation` makes the minigame, so a test can give one
    that ends at once."""
    port = session.port
    if port is None:
        raise RuntimeError("no room: a match starts only in one")
    simulation = make_simulation()
    if session.hosting:
        return HostMatch(simulation, keyboard, port, number)
    return GuestMatch(keyboard, simulation.initial_state(), port, number)


def hockey_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """The M2 match: the hockey between two PCs, this one's keyboard on its side."""
    return match_in_room(HockeySimulation, session, number, keyboard)


def build_flow(
    playing: PlayingScreen[HockeyState],
    room: RoomMatchScreen[HockeyState],
    announce: Callable[[], RoomAnnouncer],
    find: Callable[[], RoomFinder],
    listen: Callable[[], Listener],
    session: RoomSession,
) -> Flow[Screen]:
    """One object per state of the DFA (P5 pp.20-24). The minigame is the hockey, the only one so
    far. `playing` is the match against the AI and `room` the match between two PCs, each with the
    screens over it. `announce`, `find` and `listen` open the network of the room screens, so the
    tests give them a network of their own. `session` is the room this PC is in, which the screens
    of a room share. "Contra a IA" stays first: it plays with no network."""
    return Flow({
        ScreenId.MAIN_MENU: MainMenuScreen(),
        ScreenId.CHOOSE_MINIGAME: MenuScreen(
            "ESCOLHE O MINIJOGO", (MenuItem(MINIGAME_NAMES[MinigameId.HOCKEY], FlowEvent.PICKED),)
        ),
        ScreenId.CHOOSE_MODE: MenuScreen("ESCOLHE O MODO", (
            MenuItem("Contra a IA", FlowEvent.VS_AI, playing.new_match),
            MenuItem("Criar sala", FlowEvent.HOST),
            MenuItem("Procurar sala", FlowEvent.FIND),
        )),
        ScreenId.HOST_ROOM: HostRoomScreen(announce, listen, session),
        ScreenId.FIND_ROOM: FindRoomScreen(find, session),
        ScreenId.JOINING: JoiningScreen(session),
        ScreenId.LOBBY: LobbyScreen(session, room),
        ScreenId.PLAYING: playing,
        ScreenId.PAUSED: PauseScreen(playing),
        ScreenId.MATCH_OVER: MatchOverScreen(playing, playing.new_match),
        ScreenId.ROOM_MATCH: room,
        ScreenId.ROOM_MENU: RoomMenuScreen(room, session),
        ScreenId.ROOM_MATCH_OVER: RoomMatchOverScreen(room, session),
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
    # The first match number is drawn, so a game opened again does not repeat the last one's (ADR 0029).
    numbers = MatchNumbers(random.randrange(MATCH_NUMBERS))
    session = RoomSession(MinigameId.HOCKEY, numbers, open_port, connect)
    pygame.init()
    try:
        window = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        renderer = HockeyRenderer()  # F3 switches its debug drawing, whatever screen is on
        keyboard = KeyboardController()  # this PC's, for whichever match is on
        playing = PlayingScreen(keyboard, hockey_against_ai, renderer, Hud())
        room = RoomMatchScreen(session, keyboard, hockey_in_room, renderer)
        flow = build_flow(
            playing, room, lambda: open_announcer(MinigameId.HOCKEY), open_finder, open_listener, session
        )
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
        session.leave()  # closing the window is a way out of a room too: the other side is told
        pygame.quit()
