"""A match between two PCs: the screen where it is played, the menu over it and its end (ADR 0031,
ADR 0032); and the guest's playout counters, which the debug view shows over it."""

from collections.abc import Callable, Sequence
from typing import Any, Protocol

import pygame

from party.core.events import GOAL_SCORED, GameEvents, MatchEvents
from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, TEXT_COLOUR, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.services import Sound
from party.core.state import State
from party.net.lobby import Lobby
from party.net.remote_match import GUEST_SEAT, HOST_SEAT
from party.net.remote_state import PlayoutCounts
from party.net.session import RoomSession
from party.screens.match import END_INPUT_DELAY_NS, END_MENU_OFFSET, SILENT, MatchRenderer, MatchSounds, is_key_down
from party.screens.menu_panel import MenuPanel, draw_panel
from party.screens.menus import MenuItem, MenuScreen
from party.screens.screen import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS, Screen, interface_sound
from party.screens.texts import (
    LEAVE_ROOM,
    LOBBY_HINT,
    OTHER_READY,
    OTHER_WAITING,
    ROOM_END_OPTIONS,
    ROOM_MENU_TITLE,
    YOU_READY,
)
from party.ui.node import BoxNode, ImageNode, Position
from party.ui.panel import column

REMATCH_OPTION: int = 0  # "Revanche" is first, the choice most often wanted
COUNTS_SIZE: int = 24  # pixels: the default font's height for the guest's playout counters, in debug
COUNTS_PADDING: int = 6  # pixels of backdrop around them
COUNTS_GAP: int = 2  # pixels between their two lines
COUNTS_CORNER: Position = (8, 8)  # where their backdrop starts: the top left corner
COUNTS_LINE: str = "holds {}   waits {}   skips {}   late {}"
OPENING_LINE: str = "1.º segundo: {} holds, {} ticks parado"


class RoomMatch[S](Protocol):
    """What a screen uses of a match between two PCs, the host's or the guest's (ADR 0031):
    the two read the same, so the screen does not know which one it has."""

    @property
    def previous(self) -> S: ...

    @property
    def current(self) -> S: ...

    @property
    def alpha(self) -> float: ...

    @property
    def peer_silent(self) -> bool: ...

    @property
    def frame_states(self) -> Sequence[S]: ...

    @property
    def counters(self) -> PlayoutCounts | None:
        """The guest's playout counters, for the debug view; None on the host, which has no playout."""
        ...

    def advance(self, frame_ns: int) -> int: ...


def playout_lines(counts: PlayoutCounts) -> tuple[str, str]:
    """The two lines of the playout counters: the four of the whole match, then the holds of the
    first second and the ticks the picture stood on them."""
    return (
        COUNTS_LINE.format(counts.holds, counts.waits, counts.skips, counts.late),
        OPENING_LINE.format(counts.opening_holds, counts.opening_held_ticks),
    )


class PlayoutCountsPanel:
    """The guest's playout counters, in debug: two lines on a dark backdrop, as a branch of the
    scene graph (P9 p.16), in the top left corner. pygame makes a new surface for every text it
    renders, so the panel keeps the branch and makes it again only when a number changed. It is
    the idea of a Dirty Flag, from the book P4 follows (Nystrom, "Dirty Flag"), not from the
    slides, with the flag worked out by comparing the numbers with those shown, since the
    `RemoteStates` must not know the view. That copy is a new tuple per frame while F3 is on,
    against the rule of no new objects per frame: 0.04 µs (timeit), so not worth avoiding. `font`
    writes the lines; with none, the default font at COUNTS_SIZE."""

    __slots__ = ("_font", "_node", "_shown")

    def __init__(self, font: pygame.font.Font | None = None) -> None:
        if font is None:
            pygame.font.init()  # safe to call again; the screen may be made before pygame.init()
            font = pygame.font.Font(None, COUNTS_SIZE)
        self._font: pygame.font.Font = font
        self._node: BoxNode | None = None  # made on the first draw, and when a number changes
        self._shown: tuple[int, ...] = ()  # the numbers the node shows

    def draw(self, surface: pygame.Surface, counts: PlayoutCounts) -> None:
        numbers = (
            counts.holds, counts.waits, counts.skips, counts.late, counts.opening_holds, counts.opening_held_ticks,
        )
        if self._node is None or numbers != self._shown:
            lines = [ImageNode(self._font.render(line, True, TEXT_COLOUR)) for line in playout_lines(counts)]
            self._node = column(lines, COUNTS_GAP, COUNTS_PADDING, BACKDROP_COLOUR)
            self._node.offset = COUNTS_CORNER
            self._shown = numbers
        self._node.draw(surface)


def debug_off() -> bool:
    """F3 is off: a match screen built without the switch, as the tests that do not look."""
    return False


class RoomMatchScreen[S: State[Any]](Screen):
    """A match between two PCs (ADR 0032). The keys are those of a match against the AI, Esc
    included, but the match never stops, since the other PC's clock does not (ADR 0031): leaving
    the screen lets go of the keys, so this player's paddle stands still, and the match goes on.
    It is a class of its own, not a subclass of `PlayingScreen`: a subclass would not stop the
    clock that the parent's `exit` promises (Liskov, the L of SOLID). Each frame reads the room,
    then runs the match; the menu over it and the end call the same `update`, so the room and the
    match go on there too. The match is made where the lobby says it started, before the flow
    moves here (ADR 0024), and the HUD says which player is this PC's. As against the AI, the goals
    and the end go out as game events (ADR 0033), and the HUD hears the goals from `enter` to
    `exit`; the minigame's `sounds` hear the states of each frame, the menu over it included.
    `make_hud` makes the HUD of each side; a test gives one that notes what it hears. While
    `debug_on` says F3 is on, the guest's screen shows its playout counters over the HUD; the menu
    and the end draw this screen under them, so the counters read there too."""

    __slots__ = (
        "_session", "_keyboard", "_make_match", "_renderer", "_events", "_match_events", "_huds", "_is_down",
        "_sounds", "_debug_on", "_counts", "_match", "_lobby", "_number", "_hud",
    )

    def __init__(
        self,
        session: RoomSession,
        keyboard: KeyboardController,
        make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]],
        renderer: MatchRenderer[S],
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        make_hud: Callable[[int], Hud] = Hud,
        sounds: MatchSounds[S] = SILENT,
        debug_on: Callable[[], bool] = debug_off,
    ) -> None:
        self._session: RoomSession = session
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._huds: tuple[Hud, Hud] = (make_hud(HOST_SEAT), make_hud(GUEST_SEAT))  # one per side this PC may play
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._debug_on: Callable[[], bool] = debug_on
        self._counts: PlayoutCountsPanel = PlayoutCountsPanel()
        self._match: RoomMatch[S] | None = None
        self._lobby: Lobby | None = None  # the lobby that started the match above: one per room
        self._number: int | None = None  # the number of the match above
        self._hud: Hud = self._huds[HOST_SEAT]

    @property
    def match(self) -> RoomMatch[S] | None:
        """The match being played, or the last one, or None before the first."""
        return self._match

    def start_pending(self) -> bool:
        """Whether the lobby started a match that this screen does not hold yet: the first of a
        room, or a rematch. Read from the lobby's state, not its events, so a start is seen
        whichever call made it: the host's own yes starts the match inside `ready`, and the
        guest's start comes in an `update`."""
        return self._pending_number() is not None

    def follow_lobby(self) -> bool:
        """Make the match the lobby started, if there is one this screen does not hold yet; the old
        one is dropped. Returns whether it made one."""
        number = self._pending_number()
        if number is None:
            return False
        self._lobby = self._session.lobby
        self._number = number
        match = self._make_match(self._session, number, self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)
        self._hud = self._huds[HOST_SEAT if self._session.hosting else GUEST_SEAT]
        return True

    def _pending_number(self) -> int | None:
        """The number of the match the lobby started and this screen does not hold, if any. A
        number counts as held only in the lobby that started it: each PC draws its first number at
        random, so the next room may start a match with the number of the last one."""
        lobby = self._session.lobby
        if lobby is None or lobby.closed or (lobby is self._lobby and lobby.match_number == self._number):
            return None
        return lobby.match_number

    def enter(self) -> None:
        """Take the movement keys that are already down, as after the pause (ADR 0024), and hear
        the goals for the HUD until `exit` (P7 p.25)."""
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._goal)

    def exit(self) -> None:
        """Let go of every key and stop hearing goals, to the menu, to the end or out; the match is
        not stopped."""
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._goal)

    def _goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the HUD of this PC's side hears it. The
        screen subscribes this method and not that HUD's own: `follow_lobby` picks the HUD, and
        what `exit` unsubscribes must be what `enter` subscribed, whichever HUD is on by then."""
        self._hud.goal(event)

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The room first: its end, then a match it started; then the match's frame, its silence
        and what changed in it, as game events (P7 p.3), the end among them, and its states to the
        sounds. Silence ends the room as a fall, on both PCs (ADR 0031), so a fallen room publishes
        nothing more."""
        session = self._session
        session.update(frame_ns)
        if session.ended is not None:
            return FlowEvent.ROOM_ENDED
        if self.follow_lobby():
            return FlowEvent.STARTED
        match = self._room_match()
        match.advance(frame_ns)
        if match.peer_silent:
            session.lose()
            return FlowEvent.ROOM_ENDED
        self._match_events.watch(match.current)
        self._sounds.hear(match.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        match = self._room_match()
        self._renderer.draw(surface, match.previous, match.current, match.alpha)
        self._hud.draw(surface, match.current)
        counters = match.counters
        if counters is not None and self._debug_on():
            self._counts.draw(surface, counters)

    def _room_match(self) -> RoomMatch[S]:
        if self._match is None:
            raise RuntimeError("no match: the lobby must start one first")
        return self._match


class RoomMenuScreen(MenuScreen):
    """The menu over a room's match, which goes on under it (ADR 0032). Its title says so, because
    against the AI the same Esc pauses, and the match is not darkened: the panel is opaque, so the
    text keeps its contrast, and the puck moving behind says the match goes on. "Continuar" is
    first, the safe choice for an Enter after coming back to the window, and Esc goes back to the
    match too. "Sair da sala" leaves the room, and the other side is told. The match's frame goes on
    here: its end opens the end screen, and the room's end the lobby."""

    __slots__ = ("_under",)

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        super().__init__(ROOM_MENU_TITLE, (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem(LEAVE_ROOM, FlowEvent.LEAVE, session.leave),
        ))
        self._under: RoomMatchScreen[Any] = under

    def update(self, frame_ns: int) -> FlowEvent | None:
        return self._under.update(frame_ns)

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)


class RoomMatchOverScreen(Screen):
    """The end of a room's match, over its last frame, where the HUD says who won (ADR 0032).
    "Revanche" is this player's yes, as Enter in the lobby, and is not taken back (ADR 0029). Then
    the screen waits as the lobby does, with no deadline and no options, only Esc to leave, so a
    second Enter cannot leave the room by mistake; the host starts the rematch once it has both
    yeses. A line says whether the other player said yes, before this one does too, so neither
    waits without knowing why. "Sair da sala" and Esc leave the room, as the lobby's Esc does. As at
    the end against the AI, it ignores the keys for a moment and shows no options until then. The
    match's frame goes on under it, through the match's screen: the host keeps sending the last
    state, so the end reaches the guest even if some states were lost (ADR 0031)."""

    __slots__ = ("_under", "_session", "_shown_ns", "_chosen", "_panel", "_shown")

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        self._under: RoomMatchScreen[Any] = under
        self._session: RoomSession = session
        self._shown_ns: int = 0
        self._chosen: int = REMATCH_OPTION
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._shown_ns = 0
        self._chosen = REMATCH_OPTION
        self._panel = None

    def key_down(self, key: int) -> FlowEvent | None:
        if not self._ready() or self._under.start_pending():
            return None  # too soon, or the rematch already started: a second yes would be for the next one
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()
            return FlowEvent.BACK
        if self._said_yes():
            return None  # waiting for the other player: only Esc
        if key in UP_KEYS:
            self._chosen = (self._chosen - 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in DOWN_KEYS:
            self._chosen = (self._chosen + 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            if self._chosen == REMATCH_OPTION:
                self._session.ready()
                return FlowEvent.REMATCH  # the lobby changes, not the screen: the host's start moves the flow
            self._session.leave()
            return FlowEvent.LEAVE
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return self._under.update(frame_ns)

    def draw(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if not self._ready():
            return  # the result alone, until the options take keys
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = self._render()
            self._shown = version
        self._panel.choose(self._chosen)  # nothing to choose once this player said yes
        height = surface.get_height()
        draw_panel(surface, self._panel, min(height // 2 + END_MENU_OFFSET, height - self._panel.node.size[1]))

    def _render(self) -> MenuPanel:
        lobby = self._session.lobby
        other = OTHER_READY if lobby is not None and lobby.remote_ready else OTHER_WAITING
        if self._said_yes():
            return MenuPanel(None, (YOU_READY, other, LOBBY_HINT), choices=0)
        return MenuPanel(None, (*ROOM_END_OPTIONS, other), choices=len(ROOM_END_OPTIONS))

    def _said_yes(self) -> bool:
        lobby = self._session.lobby
        return lobby is not None and lobby.local_ready

    def _version(self) -> int:
        """Which of the four sets of lines is on: whether each player said yes."""
        lobby = self._session.lobby
        return 0 if lobby is None else 2 * lobby.local_ready + lobby.remote_ready

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS
