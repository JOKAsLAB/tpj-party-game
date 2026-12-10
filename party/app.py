"""The pygame side of the game: the window, its events, the frame time and the flow's screens. How
each minigame's match is made is in `party.matches`."""

import random
import sys
import time
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any

import pygame

from party.core.events import GOAL_SCORED, MATCH_OVER, GameEvents
from party.core.flow import Flow, FlowEvent, ScreenId
from party.core.hud import Hud
from party.core.images import IMAGES_DIR, load_images
from party.core.keyboard import DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.mixer_audio import SOUNDS_DIR, MixerAudio, ask_for_mixer
from party.core.services import Audio, Images, Sound, services
from party.core.state import MinigameId
from party.matches import (
    AGAINST_AI,
    AGAINST_AI_LABEL,
    NETWORKED,
    AIOption,
    Debuggable,
    MinigameChoice,
    MinigameRenderers,
    MinigameSounds,
    clearing_targets,
    paint_against_ai,
    paint_codes,
    petanque_levels,
    room_match,
)
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH
from party.minigames.hockey.sounds import HockeySounds
from party.minigames.paint.ai import AIPaths
from party.minigames.paint.renderer import PaintRenderer
from party.minigames.petanque.mcts import MctsTargets
from party.minigames.petanque.renderer import PetanqueRenderer
from party.net.datagrams import open_port
from party.net.link import connect, open_listener
from party.net.lobby import MatchNumbers
from party.net.match import MATCH_NUMBERS
from party.net.rooms import RoomAnnouncer, RoomFinder, open_announcer, open_finder
from party.net.session import Listener, RoomSession
from party.screens.match import MatchOverScreen, PauseScreen, PlayingScreen
from party.screens.menus import ChangingMenuScreen, MainMenuScreen, MenuItem, MenuScreen
from party.screens.room_match import RoomMatchOverScreen, RoomMatchScreen, RoomMenuScreen
from party.screens.rooms import FindRoomScreen, HostRoomScreen, JoiningScreen, LobbyScreen
from party.screens.screen import Screen
from party.screens.texts import MINIGAME_NAMES

WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing without vsync; the simulation keeps its own tick rate
VSYNC_GUARD_FPS: int = 500  # with vsync, above common screens (up to 360 Hz): it only stops a driver that never waits
NO_FAST_RENDERER: str = "no fast renderer available"  # pygame's warning when SDL draws without a graphics card
IMAGES_NOT_LOADED: str = (
    "The game's pictures did not load, so it draws without them; python -m tools.make_images makes them again"
)
SOUNDS_NOT_LOADED: str = (
    "The game's sounds did not load, so it plays without them; python -m tools.make_sounds makes them again"
)


def open_window() -> tuple[pygame.Surface, int]:
    """The game's window, with vsync if the PC gives it, and the cap of `Clock.tick` that goes with
    it: the pace of the frames in the game loop (P7 p.6; ADR 0059). With vsync, the flip waits for the screen to end a refresh, so the frames come at
    the screen's own rate and each one is shown whole; the cap is only a guard for a driver that
    accepts the vsync and never waits. A PC with no vsync raises pygame.error, and one where SDL
    draws without a graphics card (the dummy driver of the tests) only warns: both open the window
    without vsync, capped at MAX_FPS."""
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("error", message=NO_FAST_RENDERER)
            return pygame.display.set_mode(WINDOW_SIZE, vsync=1), VSYNC_GUARD_FPS
    except (pygame.error, Warning):
        return pygame.display.set_mode(WINDOW_SIZE), MAX_FPS


def build_flow(
    playing: PlayingScreen[Any],
    room: RoomMatchScreen[Any],
    announce: Callable[[], RoomAnnouncer],
    find: Callable[[], RoomFinder],
    listen: Callable[[], Listener],
    session: RoomSession,
    events: GameEvents,
    choice: MinigameChoice,
    codes: Mapping[str, Callable[[], None]] | None = None,
) -> Flow[Screen]:
    """One object per state of the DFA (P5 pp.20-24). Each option of the minigame menu writes its
    minigame into `choice`, which the mode menu and `playing` read. `playing` is the match against
    the AI and `room` the match between two PCs, each with the screens over it. The mode menu has
    an option for each of the minigame's options against the AI (the petanque's levels), which
    writes it into `choice` too; rooms are offered
    only for a minigame already played over the network (NETWORKED). `announce`, `find` and
    `listen` open the network of the room screens, so the tests give them a network of their own.
    `session` is the room this PC is in, which the screens of a room share. "Contra a IA" stays
    first: it plays with no network. `events` carries the game events: the end of a match, which
    either match screen publishes, moves the flow (ADR 0033). `codes` are what each code typed on
    the main menu does (#40)."""
    def play_level(level: int) -> None:
        choice.choose_level(level)
        playing.new_match()

    against_ai = {  # made once, so the mode menu sees the same options on every visit
        minigame: tuple(
            MenuItem(option.label, FlowEvent.VS_AI, partial(play_level, level))
            for level, option in enumerate(choice.options(minigame))
        )
        for minigame in choice.minigames
    }
    # The room plays what was picked.
    host = MenuItem("Criar sala", FlowEvent.HOST, lambda: session.choose(choice.chosen))
    rooms = (host, MenuItem("Procurar sala", FlowEvent.FIND))

    def modes() -> tuple[MenuItem, ...]:
        options = against_ai[choice.chosen]
        return options + rooms if choice.networked else options

    flow: Flow[Screen] = Flow({
        ScreenId.MAIN_MENU: MainMenuScreen(codes),
        ScreenId.CHOOSE_MINIGAME: MenuScreen("ESCOLHE O MINIJOGO", tuple(
            MenuItem(MINIGAME_NAMES[minigame], FlowEvent.PICKED, partial(choice.choose, minigame))
            for minigame in choice.minigames
        )),
        ScreenId.CHOOSE_MODE: ChangingMenuScreen("ESCOLHE O MODO", modes),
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

    def end_match(_event: pygame.event.Event) -> None:
        """Handler of MATCH_OVER (Observer, P4 p.14): the end becomes the flow's input symbol
        MATCH_ENDED (P5 p.23), whatever screen is on. The table says where it leads; a screen
        without that pair stays, as the DFA is complete (P5 p.8)."""
        flow.fire(FlowEvent.MATCH_ENDED)

    events.subscribe(MATCH_OVER, end_match)  # for the flow's whole life, which is the game's
    return flow


def play_goal(_event: pygame.event.Event) -> None:
    """Handler of GOAL_SCORED (Observer, P4 p.14): asks the Service Locator for the audio as it
    plays (P4 pp.36-37), so it never knows which provider makes the sound, and a provider swapped
    mid-game is heard from the next sound on (ADR 0034)."""
    services.get_audio().play(Sound.GOAL)


def play_match_over(_event: pygame.event.Event) -> None:
    """Handler of MATCH_OVER, as `play_goal`."""
    services.get_audio().play(Sound.MATCH_OVER)


def subscribe_sounds(events: GameEvents) -> None:
    """The sounds of the game events: the goal and the end of a match, on this PC, whatever screen
    is on, against the AI or in a room, where both PCs publish them (ADR 0033). The handlers are
    the module's, the same objects on every call, so subscribing twice raises (P7 p.25)."""
    events.subscribe(GOAL_SCORED, play_goal)  # for the game's whole life, as the flow's handler
    events.subscribe(MATCH_OVER, play_match_over)


def start_audio(directory: Path = SOUNDS_DIR) -> Audio | None:
    """The real audio service, after pygame.init; None, which leaves the null service, when this PC
    has no mixer to give or a sound file is missing or broken: the game then runs silent instead
    of stopping (ADR 0055). A file that failed gets a warning in the terminal, with how to make the
    sounds again; a PC with no mixer, none."""
    if pygame.mixer.get_init() is None:
        return None
    try:
        return MixerAudio(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{SOUNDS_NOT_LOADED} ({error})", file=sys.stderr)
        return None


def start_images(directory: Path = IMAGES_DIR) -> Images | None:
    """The real images service, after the window opens; None, which leaves the null service, when a
    picture is missing or broken: the game then draws by code, as it did before the images, instead
    of stopping (ADR 0060). All or none, so no screen shows half its pictures. The warning goes to
    the terminal, with what failed and how to make the pictures again."""
    try:
        return load_images(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{IMAGES_NOT_LOADED} ({error})", file=sys.stderr)
        return None


def switch_debug(event: pygame.event.Event, renderer: Debuggable) -> bool:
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


def deliver_events(
    pending: Iterable[pygame.event.Event], events: GameEvents, flow: Flow[Screen], renderer: Debuggable
) -> None:
    """The start of a frame (P7 p.13): the events taken from pygame's queue, in its order. A game
    event goes to its handlers, F3 to the debug drawing, and the rest to the flow. pygame reads the
    keys and the focus from the system when the loop takes the queue, so the game events the last
    frame published come out before them; one that came out after them still lands (ADR 0033)."""
    for event in pending:
        if not events.dispatch(event) and not switch_debug(event, renderer):
            handle_event(event, flow)


def update_screen(flow: Flow[Screen], frame_ns: int) -> None:
    """One frame of real time for the screen that is on, after the frame's events, as in the tick
    of P5 p.23: the transitions first, then the screen they left on works. What that screen says
    happened (the room ended, for one) moves the flow too."""
    meaning = flow.screen.update(frame_ns)
    if meaning is not None:
        flow.fire(meaning)


def run(max_seconds: float | None = None, keys: Sequence[int] = (), tap_to_charge: bool = False) -> int:
    """Open the window on the main menu and run until the flow reaches EXIT or `max_seconds` pass.
    `keys` are pressed and released, in order, before the first frame: the smoke test goes into a
    match with them. `tap_to_charge` makes the charge key work by two taps instead of being held
    (#80). Returns the last tick of the match being played, 0 if none was started."""
    # The first match number is drawn, so a game opened again does not repeat the last one's (ADR 0029).
    numbers = MatchNumbers(random.randrange(MATCH_NUMBERS))
    session = RoomSession(MinigameId.HOCKEY, numbers, open_port, connect)
    ask_for_mixer()
    pygame.init()
    try:
        services.provide_audio(start_audio())
        window, frame_cap = open_window()
        services.provide_images(start_images())  # after the window: convert needs its pixel format
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        # F3 switches their debug drawing, whatever screen is on
        paths = AIPaths()  # the Pinta AI's plan, which its renderer draws in debug
        paint_renderer = PaintRenderer(paths)
        targets = MctsTargets()  # the petanque's hard AI's last search, which its renderer draws in debug
        renderer = MinigameRenderers({
            MinigameId.HOCKEY: HockeyRenderer(), MinigameId.PAINT: paint_renderer,
            MinigameId.PETANQUE: PetanqueRenderer(targets=targets),
        })
        keyboard = KeyboardController(tap_to_charge=tap_to_charge)  # this PC's, for whichever match is on
        events = GameEvents()  # posts to pygame's queue, which the loop below empties every frame
        paint = (AIOption(AGAINST_AI_LABEL, partial(paint_against_ai, paths=paths)),)  # its path in F3
        choice = MinigameChoice(
            AGAINST_AI | {MinigameId.PAINT: paint, MinigameId.PETANQUE: petanque_levels(targets)}, NETWORKED
        )
        sounds = MinigameSounds({MinigameId.HOCKEY: HockeySounds()})
        playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, clearing_targets(targets, choice.against_ai), renderer, Hud(), events, sounds=sounds
        )
        room: RoomMatchScreen[Any] = RoomMatchScreen(
            session, keyboard, clearing_targets(targets, room_match), renderer, events, sounds=sounds,
            debug_on=lambda: renderer.debug,  # F3 shows the guest's playout counters too
        )
        flow = build_flow(
            playing, room, lambda: open_announcer(choice.chosen), open_finder, open_listener, session, events,
            choice, paint_codes(paint_renderer),
        )
        subscribe_sounds(events)
        for key in keys:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        while not flow.finished:
            deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
            now = time.perf_counter_ns()
            update_screen(flow, now - last)  # the match advances only on its own screen
            last = now
            flow.screen.draw(window)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(frame_cap)
            if max_ns is not None and now - started >= max_ns:
                break
        return 0 if playing.match is None else playing.match.current.tick
    finally:
        session.leave()  # closing the window is a way out of a room too: the other side is told
        services.provide_audio(None)  # the null service back: no sound of a closed mixer is left to play
        services.provide_images(None)  # and no picture of a closed window is left to draw
        pygame.quit()
