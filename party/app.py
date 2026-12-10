"""The pygame side of the game: the window, its events, the frame time and the flow's screens."""

import random
import sys
import time
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Protocol

import pygame

from party.core.controller import Controller
from party.core.events import GOAL_SCORED, MATCH_OVER, GameEvents
from party.core.flow import Flow, FlowEvent, ScreenId
from party.core.hud import Hud
from party.core.images import IMAGES_DIR, load_images
from party.core.keyboard import DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop, Simulation
from party.core.mixer_audio import SOUNDS_DIR, MixerAudio, ask_for_mixer
from party.core.services import Audio, Images, Sound, services
from party.core.state import MinigameId, State
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.sounds import HockeySounds
from party.minigames.hockey.state import HockeyState
from party.minigames.paint.arena import MAX_SEED, OPEN_SEED
from party.minigames.paint.ai import AIPaths, PaintAI
from party.minigames.paint.codec import PaintCodec
from party.minigames.paint.renderer import PALETTES, PaintRenderer
from party.minigames.paint.simulation import PaintSimulation
from party.minigames.paint.state import PaintState
from party.minigames.petanque.ai import PetanqueAI, ThrowPlanner
from party.minigames.petanque.mcts import MctsPlanner, MctsTargets
from party.minigames.petanque.net import NET_INVERSE
from party.minigames.petanque.renderer import PetanqueRenderer
from party.minigames.petanque.room import ThrowSender
from party.minigames.petanque.search import EASY_DEPTH, MEDIUM_DEPTH, MinimaxPlanner
from party.minigames.petanque.simulation import PetanqueSimulation
from party.minigames.petanque.state import PetanqueState
from party.net.datagrams import open_port
from party.net.link import connect, open_listener
from party.net.lobby import GuestLobby, HostLobby, MatchNumbers
from party.net.match import MATCH_NUMBERS
from party.net.remote_match import GUEST_SEAT, GuestMatch, HostMatch
from party.net.remote_state import StateCodec
from party.net.rooms import RoomAnnouncer, RoomFinder, open_announcer, open_finder
from party.net.session import Listener, RoomSession
from party.screens.match import MatchOverScreen, MatchRenderer, MatchSounds, PauseScreen, PlayingScreen
from party.screens.menus import ChangingMenuScreen, MainMenuScreen, MenuItem, MenuScreen
from party.screens.room_match import RoomMatch, RoomMatchOverScreen, RoomMatchScreen, RoomMenuScreen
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


def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def paint_against_ai(keyboard: KeyboardController, paths: AIPaths | None = None) -> GameLoop[PaintState]:
    """The Pinta against the AI: this PC's keyboard plays the left seat, the AI the right one, in an
    arena from a seed drawn at random, never the open one (ADR 0046). The AI writes the path it
    plans into `paths`, for the debug view (ADR 0047)."""
    seed = random.randint(OPEN_SEED + 1, MAX_SEED)
    return GameLoop(PaintSimulation(seed), (keyboard, PaintAI(1, paths)), FixedStep())


def petanque_against_ai(keyboard: KeyboardController, planner: Callable[[], ThrowPlanner]) -> GameLoop[PetanqueState]:
    """The petanque against the AI: this PC's keyboard plays the left seat, which throws first, and
    the AI the right one, with the planner `planner` makes: MINIMAX (ADR 0050) or MCTS (ADR 0051),
    each aiming with the neural network (ADR 0052). The keyboard's seat may undo its last throw
    with U (ADR 0053)."""
    return GameLoop(PetanqueSimulation(undo_seat=0), (keyboard, PetanqueAI(1, planner())), FixedStep())


MatchMaker = Callable[[KeyboardController], GameLoop[Any]]  # makes a match against the AI


@dataclass(frozen=True, slots=True)
class AIOption:
    """One way to play a minigame against the AI, an option of the mode menu: its words, and what
    makes its match. A minigame with AI levels has one option for each."""

    label: str
    make: MatchMaker


AGAINST_AI_LABEL: str = "Contra a IA"
EASY_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, EASY_DEPTH, inverse=NET_INVERSE)
MEDIUM_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE)
HARD_PLANNER: partial[MctsPlanner] = partial(MctsPlanner, inverse=NET_INVERSE)  # a partial: the debug view adds its targets


def petanque_levels(targets: MctsTargets | None = None) -> tuple[AIOption, ...]:
    """The petanque's levels in the mode menu, the easiest first. The hard AI writes its last search
    into `targets`, for the debug view."""
    hard: Callable[[], ThrowPlanner] = partial(HARD_PLANNER, targets=targets)
    return (
        AIOption(f"{AGAINST_AI_LABEL}: fácil", partial(petanque_against_ai, planner=EASY_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: médio", partial(petanque_against_ai, planner=MEDIUM_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: difícil", partial(petanque_against_ai, planner=hard)),
    )


# In the menu's order. Each minigame's first option is the one the smoke test plays (SMOKE_RUNS).
AGAINST_AI: dict[MinigameId, tuple[AIOption, ...]] = {
    MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
    MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
    MinigameId.PETANQUE: petanque_levels(),
}
NETWORKED: frozenset[MinigameId] = frozenset({MinigameId.HOCKEY, MinigameId.PAINT, MinigameId.PETANQUE})


def clearing_targets[**P, M](targets: MctsTargets, make: Callable[P, M]) -> Callable[P, M]:
    """`make`, which first empties `targets`: every match starts with no search in the debug view,
    whatever its level or room, and a rematch shows none before the hard AI's first search."""
    def make_clear(*args: P.args, **kwargs: P.kwargs) -> M:
        targets.clear()
        return make(*args, **kwargs)
    return make_clear


class MinigameChoice:
    """The minigame picked on the menu, and its option against the AI, which the mode menu and the
    match against the AI read. It lives outside the flow's states, like the match of the playing
    screen: a DFA remembers only its state (P5 p.7), and the minigame is a choice of the player,
    not a state of the flow."""

    __slots__ = ("_against_ai", "_networked", "_chosen", "_level")

    def __init__(
        self, against_ai: Mapping[MinigameId, Sequence[AIOption]], networked: frozenset[MinigameId]
    ) -> None:
        if not against_ai:
            raise ValueError("there must be a minigame to choose")
        if not all(against_ai.values()):
            raise ValueError("every minigame needs an option against the AI")
        self._against_ai: dict[MinigameId, tuple[AIOption, ...]] = {
            minigame: tuple(options) for minigame, options in against_ai.items()
        }
        self._networked: frozenset[MinigameId] = networked
        self._chosen: MinigameId = next(iter(self._against_ai))
        self._level: int = 0  # the chosen minigame's option against the AI

    @property
    def minigames(self) -> tuple[MinigameId, ...]:
        """The minigames, in the order the menu shows them."""
        return tuple(self._against_ai)

    @property
    def chosen(self) -> MinigameId:
        return self._chosen

    @property
    def networked(self) -> bool:
        """Whether the chosen minigame can be played in a room yet."""
        return self._chosen in self._networked

    @property
    def level(self) -> int:
        """The chosen option against the AI, an index into `options`."""
        return self._level

    def options(self, minigame: MinigameId) -> tuple[AIOption, ...]:
        """`minigame`'s options against the AI, in the menu's order."""
        return self._against_ai[minigame]

    def choose(self, minigame: MinigameId) -> None:
        """Pick `minigame`, with its first option against the AI until another is picked."""
        if minigame not in self._against_ai:
            raise ValueError(f"no minigame {minigame!r} to choose")
        self._chosen = minigame
        self._level = 0

    def choose_level(self, level: int) -> None:
        if not 0 <= level < len(self._against_ai[self._chosen]):
            raise ValueError(f"no option {level} against the AI for {self._chosen!r}")
        self._level = level

    def against_ai(self, keyboard: KeyboardController) -> GameLoop[Any]:
        """A new match of the chosen minigame against the AI, with the chosen option: a rematch
        keeps it."""
        return self._against_ai[self._chosen][self._level].make(keyboard)


class Debuggable(Protocol):
    """Whatever F3 switches: a drawing with a debug view."""

    debug: bool


class DebugRenderer[S](MatchRenderer[S], Debuggable, Protocol):
    """A minigame's renderer: it draws a frame and has a debug view."""


class MinigameRenderers:
    """Draws each state with its own minigame's renderer, picked by the id the state carries
    (`MINIGAME`), so a match screen holds one renderer whatever the minigame. F3 switches the
    debug view of all of them at once: it stays on from one minigame to the next."""

    __slots__ = ("_renderers", "_debug")

    def __init__(self, renderers: Mapping[MinigameId, DebugRenderer[Any]]) -> None:
        self._renderers: dict[MinigameId, DebugRenderer[Any]] = dict(renderers)
        self._debug: bool = False

    @property
    def debug(self) -> bool:
        return self._debug

    @debug.setter
    def debug(self, on: bool) -> None:
        self._debug = on
        for renderer in self._renderers.values():
            renderer.debug = on

    def draw(self, surface: pygame.Surface, previous: State[Any], current: State[Any], alpha: float) -> None:
        self._renderers[current.MINIGAME].draw(surface, previous, current, alpha)


class MinigameSounds:
    """Plays each match with its own minigame's sounds, picked by the id the states carry
    (`MINIGAME`), as MinigameRenderers draws it, so a match screen holds one whatever the minigame.
    A minigame with none of its own (ADR 0062) plays only what sounds from the game events (ADR
    0056): the petanque, the goal (a round's points) and the end; the Pinta, only the end."""

    __slots__ = ("_sounds",)

    def __init__(self, sounds: Mapping[MinigameId, MatchSounds[Any]]) -> None:
        self._sounds: dict[MinigameId, MatchSounds[Any]] = dict(sounds)

    def start(self, first: State[Any]) -> None:
        sounds = self._sounds.get(first.MINIGAME)
        if sounds is not None:
            sounds.start(first)

    def hear(self, states: Sequence[State[Any]]) -> None:
        if not states:  # a frame that ran no tick
            return
        sounds = self._sounds.get(states[0].MINIGAME)
        if sounds is not None:
            sounds.hear(states)


def match_in_room[S: State[Any]](
    make_simulation: Callable[[], Simulation[S]], session: RoomSession, number: int, keyboard: Controller[S],
    make_codec: Callable[[], StateCodec[S]] | None = None,
) -> RoomMatch[S]:
    """A room's match, number `number` (ADR 0031): the host runs the minigame, with its keyboard on
    seat 0; the guest runs none, sends its keyboard's commands and draws the host's states, from the
    tick-0 state, the same on both PCs. `make_simulation` makes the minigame, so a test can give one
    that ends at once. `make_codec` makes the codec of this side, if the states do not go whole
    (ADR 0048)."""
    port = session.port
    if port is None:
        raise RuntimeError("no room: a match starts only in one")
    simulation = make_simulation()
    codec = None if make_codec is None else make_codec()
    if session.hosting:
        return HostMatch(simulation, keyboard, port, number, codec)
    return GuestMatch(keyboard, simulation.initial_state(), port, number, codec)


def hockey_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """The M2 match: the hockey between two PCs, this one's keyboard on its side."""
    return match_in_room(HockeySimulation, session, number, keyboard)


def paint_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PaintState]:
    """The Pinta between two PCs, in the arena of the seed the host drew and sent in the lobby's
    Start, the same on both (ADR 0046). Only the cells that changed travel (PaintCodec, ADR 0048)."""
    lobby = session.lobby
    if lobby is None or lobby.match_seed is None:
        raise RuntimeError("no match started: its seed comes in the lobby's Start")
    return match_in_room(partial(PaintSimulation, lobby.match_seed), session, number, keyboard, PaintCodec)


def petanque_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PetanqueState]:
    """The petanque between two PCs (ADR 0054). The state goes by UDP, whole, as the hockey's; the
    guest's turning and charging too, so the host shows them. But the guest's throw goes by TCP,
    with the aim and the charge the guest saw: on the guest, its keyboard is wrapped in a
    `ThrowSender`, which sends it through the lobby; on the host, the simulation takes the guest's
    throws from the lobby's inbox and not from its Release. No undo: the two would have to agree."""
    lobby = session.lobby
    if isinstance(lobby, HostLobby):
        simulation = partial(PetanqueSimulation, remote_seat=GUEST_SEAT, throws=lobby.throws)
        return match_in_room(simulation, session, number, keyboard)
    if isinstance(lobby, GuestLobby):
        return match_in_room(PetanqueSimulation, session, number, ThrowSender(keyboard, lobby.throw, GUEST_SEAT))
    raise RuntimeError("no room: a match starts only in one")


RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]
ROOM_MATCHES: dict[MinigameId, RoomFactory] = {  # every minigame in NETWORKED
    MinigameId.HOCKEY: hockey_in_room,
    MinigameId.PAINT: paint_in_room,
    MinigameId.PETANQUE: petanque_in_room,
}


def room_match(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[Any]:
    """The room's match, of the minigame the room plays: the host chose it on the menu, and the
    guest learnt it from the lobby's Welcome."""
    lobby = session.lobby
    if lobby is None or lobby.minigame is None:
        raise RuntimeError("no room: a match starts only in one")
    return ROOM_MATCHES[lobby.minigame](session, number, keyboard)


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


def paint_codes(renderer: PaintRenderer) -> dict[str, Callable[[], None]]:
    """The main menu's codes (#40): each is the name of a palette of the Pinta, and typing it makes
    `renderer` draw with that palette, on this PC only and for as long as the game is open. Against
    the AI or in a room, the same renderer draws the Pinta, so the palette holds for both."""
    return {code: partial(renderer.use_palette, palette) for code, palette in PALETTES.items()}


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
