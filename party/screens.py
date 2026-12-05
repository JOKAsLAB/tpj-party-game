"""The screens of the game's flow: one object per state of the DFA in `party.core.flow` (State,
P4 pp.20-22; P5 pp.19-24). The window loop hands the screen that is on each key, each frame and
the drawing, and the same key does something different on each screen."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import pygame

from party.core.codes import ALPHABET, OTHER_KEY, CodeRecogniser
from party.core.events import GOAL_SCORED, GameEvents, MatchEvents
from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, TEXT_COLOUR, Colour, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, GameLoop
from party.core.services import Sound, services
from party.core.state import MinigameId, State
from party.net.lobby import Lobby, LobbyEvent
from party.net.remote_match import GUEST_SEAT, HOST_SEAT
from party.net.remote_state import PlayoutCounts
from party.net.rooms import Room, RoomAnnouncer, RoomFinder
from party.net.session import Listener, RoomSession
from party.ui.node import BoxNode, ImageNode, Position
from party.ui.panel import centred, column

UP_KEYS: frozenset[int] = frozenset({pygame.K_UP, pygame.K_w})
DOWN_KEYS: frozenset[int] = frozenset({pygame.K_DOWN, pygame.K_s})
CONFIRM_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
TITLE_SIZE: int = 72  # pixels: the default font's height for a menu's title
ITEM_SIZE: int = 48  # pixels: the default font's height for each option, readable from the sofa
LINE_GAP: int = 12  # pixels between two lines of a menu
MARKER: str = ">"  # on the left of the chosen option, so the choice does not rest on colour alone
MARKER_GAP: int = 16  # pixels between the marker and its option
PANEL_PADDING: int = 32  # pixels of backdrop around a menu's lines
CHOSEN_COLOUR: Colour = (255, 210, 90)
MENU_BACKGROUND: Colour = (20, 24, 32)  # behind the menus outside a match
DIM_ALPHA: int = 150  # of 255: how much the pause darkens the stopped match under it
END_MENU_OFFSET: int = 110  # pixels below the centre: the end's options go under the HUD's result
END_INPUT_DELAY_NS: int = NANOSECONDS_PER_SECOND // 2  # how long the end of a match ignores keys
GAME_TITLE: str = "PARTY GAME"
CODE_NOTICE: str = "Tinta {} desbloqueada"  # under the main menu, with the code that was typed
MINIGAME_NAMES: dict[MinigameId, str] = {
    MinigameId.HOCKEY: "Hóquei", MinigameId.PAINT: "Pinta a arena", MinigameId.PETANQUE: "Petanca",
}
HOST_TITLE: str = "CRIAR SALA"
FIND_TITLE: str = "PROCURAR SALA"
WAITING: str = "À espera de outro jogador…"
SEARCHING: str = "À procura de salas…"
NO_NETWORK: tuple[str, ...] = ("Sem rede.", "Liga o Wi-Fi e volta a entrar.")
ROOM_TAKEN: tuple[str, ...] = ("Este PC já tem uma sala.", "Fecha o outro jogo e volta.")
JOIN_TITLE: str = "A ENTRAR"
JOINING: str = "A ligar à sala…"
JOIN_FAILED: tuple[str, ...] = ("Não deu para entrar.", "A sala fechou ou está cheia.")
LOBBY_TITLE: str = "SALA"
YOU_WAITING: str = "Tu: Enter para começar"
YOU_READY: str = "Tu: a postos"
OTHER_WAITING: str = "Outro jogador: a decidir"
OTHER_READY: str = "Outro jogador: a postos"
OTHER_LEFT: str = "O outro jogador saiu."
CONNECTION_LOST: str = "A ligação caiu."
BACK_HINT: str = "Esc: voltar"  # on the screens with no options, where nothing else says how to leave
LOBBY_HINT: str = "Esc: sair da sala"
ROOM_MENU_TITLE: str = "A PARTIDA CONTINUA"  # not "PAUSA": a room's match never stops (ADR 0031)
LEAVE_ROOM: str = "Sair da sala"
ROOM_END_OPTIONS: tuple[str, ...] = ("Revanche", LEAVE_ROOM)  # at the end of a room's match, before this yes
REMATCH_OPTION: int = 0  # "Revanche" is first, the choice most often wanted
MAX_ROOMS_SHOWN: int = 6  # rooms listed at most; with more, a line says how many are left out
MAX_ADDRESSES_SHOWN: int = 3  # this PC's IPs on the host's screen, one per line: Wi-Fi and a few virtual
COUNTS_SIZE: int = 24  # pixels: the default font's height for the guest's playout counters, in debug
COUNTS_PADDING: int = 6  # pixels of backdrop around them
COUNTS_GAP: int = 2  # pixels between their two lines
COUNTS_CORNER: Position = (8, 8)  # where their backdrop starts: the top left corner
COUNTS_LINE: str = "holds {}   waits {}   skips {}   late {}"
OPENING_LINE: str = "1.º segundo: {} holds, {} ticks parado"


def interface_sound(sound: Sound) -> None:
    """Play a sound of the interface through the Service Locator (P4 pp.36-37): the screens never
    know which provider makes it, and the null service keeps the tests silent."""
    services.get_audio().play(sound)


def draw_menu_background(surface: pygame.Surface) -> None:
    """What the menus outside a match go over: the picture from the images service, asked for on
    each frame as the sounds are (P4 pp.36-37; ADR 0060), or the plain colour with the null
    service. A blit at the corner and no scaling: the picture is made at the window's size."""
    picture = services.get_images().menu_background()
    if picture is None:
        surface.fill(MENU_BACKGROUND)
    else:
        surface.blit(picture, (0, 0))


class Screen:
    """State (P4 pp.20-22; P5 p.20): one object per screen of the flow. Here every call does
    nothing, and each screen redefines only what it needs, so the window loop makes the same calls
    whatever the screen, with no `if` on which one is on (P5 p.21). The flow calls `enter` and
    `exit` (P5 p.19); the window loop calls the rest. The EXIT screen is an object of this class."""

    __slots__ = ()

    def enter(self) -> None:
        """Runs once, when the flow moves to this screen."""

    def exit(self) -> None:
        """Runs once, when the flow leaves this screen."""

    def key_down(self, key: int) -> FlowEvent | None:
        """A key went down; returns the input symbol it means for the flow, if any."""
        return None

    def key_up(self, key: int) -> None:
        """A key went up."""

    def update(self, frame_ns: int) -> FlowEvent | None:
        """One frame of real time went by; returns what happened, for the flow, if anything."""
        return None

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the screen on `surface`."""


class MenuPanel:
    """The look of every menu, as a branch of the scene graph (P9 p.16): the title and the lines
    stacked on a dark backdrop, which is the branch's root. The first `choices` lines can be
    chosen: all of them with None, none with 0. Each of those has two images, rendered once, one
    plain and one in the chosen colour. The chosen line shows the second and holds the marker as
    its child, on its left, so choosing another line swaps two images and moves the marker to
    another parent, and the tree places it: nothing is rendered. The backdrop leaves room for the
    marker on both sides of the widest line, so the lines stay centred and the choice moves nothing
    else. pygame makes a new surface for every text it renders, so a panel is made once per menu,
    or when a screen's lines change, never on every frame."""

    __slots__ = ("_node", "_lines", "_plain", "_lit", "_marker", "_chosen")

    def __init__(self, title: str | None, lines: Sequence[str], choices: int | None = None) -> None:
        count = len(lines) if choices is None else choices
        if not lines or not 0 <= count <= len(lines):
            raise ValueError(f"a panel needs a line, and 0 to {len(lines)} of them to choose; got {choices}")
        pygame.font.init()  # safe to call again; the menu may be made before pygame.init()
        title_font = pygame.font.Font(None, TITLE_SIZE)
        item_font = pygame.font.Font(None, ITEM_SIZE)
        self._plain: tuple[pygame.Surface, ...] = tuple(item_font.render(line, True, TEXT_COLOUR) for line in lines)
        self._lit: tuple[pygame.Surface, ...] = tuple(
            item_font.render(line, True, CHOSEN_COLOUR) for line in lines[:count]
        )
        self._lines: tuple[ImageNode, ...] = tuple(ImageNode(image) for image in self._plain)
        marker = item_font.render(MARKER, True, CHOSEN_COLOUR)
        self._marker: ImageNode = ImageNode(marker, (-MARKER_GAP - marker.get_width(), 0))  # left of its line
        heading = () if title is None else (ImageNode(title_font.render(title, True, TEXT_COLOUR)),)
        lines_width = max(image.get_width() for image in self._plain) + 2 * (marker.get_width() + MARKER_GAP)
        self._node: BoxNode = column((*heading, *self._lines), LINE_GAP, PANEL_PADDING, BACKDROP_COLOUR, lines_width)
        self._chosen: int | None = None  # None while no line is chosen
        if count:
            self.choose(0)

    @property
    def node(self) -> BoxNode:
        """The branch's root, the backdrop: placing it places the whole panel."""
        return self._node

    @property
    def lines(self) -> tuple[ImageNode, ...]:
        """The nodes of the lines, top to bottom, without the title."""
        return self._lines

    @property
    def marker(self) -> ImageNode:
        return self._marker

    def choose(self, index: int) -> None:
        """Makes line `index` the chosen one. With no line to choose, there is none to make, and
        this does nothing."""
        if not self._lit or index == self._chosen:
            return
        if not 0 <= index < len(self._lit):
            raise ValueError(f"only lines 0 to {len(self._lit) - 1} can be chosen; got {index}")
        if self._chosen is not None:
            self._lines[self._chosen].image = self._plain[self._chosen]
        line = self._lines[index]
        line.image = self._lit[index]
        line.add(self._marker)  # leaves the line it was on
        self._chosen = index


def draw_panel(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down: the screen places the panel's
    root, and the tree places the rest."""
    node = panel.node
    node.offset = (centred(surface.get_width(), node.size[0]), top)
    node.draw(surface)


@dataclass(frozen=True, slots=True)
class MenuItem:
    """One option of a menu: its words, the input symbol it gives the flow, and what it does just
    before that, if anything (a new match, for instance)."""

    label: str
    event: FlowEvent
    action: Callable[[], None] | None = None


class MenuScreen(Screen):
    """A list of options: up and down move the choice, Enter or Space confirms it, and Esc goes
    back. The menus that differ only in their options are objects of this class; the screens that
    behave differently are subclasses. A menu makes its panel once, the first time it is drawn,
    and every frame after that draws the same tree; moving the choice renders nothing."""

    __slots__ = ("_title", "_items", "_chosen", "_panel")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panel: MenuPanel | None = None  # made on the first draw

    @property
    def chosen(self) -> MenuItem:
        return self._items[self._chosen]

    @property
    def items(self) -> tuple[MenuItem, ...]:
        """The options, top to bottom."""
        return self._items

    def enter(self) -> None:
        """Each visit starts on the first option, the one most often wanted."""
        self._chosen = 0

    def key_down(self, key: int) -> FlowEvent | None:
        if key in UP_KEYS:
            self._move(-1)
        elif key in DOWN_KEYS:
            self._move(1)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def _move(self, step: int) -> None:
        """Move the choice `step` options, wrapping around. With one option nothing moves, so
        nothing sounds: a sound says something changed."""
        if len(self._items) > 1:
            self._chosen = (self._chosen + step) % len(self._items)
            interface_sound(Sound.MENU_MOVE)

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu, and how it sounds: going back, unless a subclass says otherwise."""
        interface_sound(Sound.MENU_BACK)
        return FlowEvent.BACK

    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if self._panel is None:
            self._panel = MenuPanel(self._title, [item.label for item in self._items])
        self._panel.choose(self._chosen)
        draw_panel(surface, self._panel, self._panel_top(surface, self._panel.node.size[1]))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: the menus' background, unless a subclass says otherwise."""
        draw_menu_background(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        """Where the menu's panel, `height` pixels tall, starts: centred, unless a subclass says otherwise."""
        return centred(surface.get_height(), height)


class ChangingMenuScreen(MenuScreen):
    """A menu whose options hang on a choice made on an earlier screen, as the modes hang on the
    minigame: a minigame not yet played over the network offers no rooms. `options` gives them, and
    each visit reads them again; the panel is made again only when they changed."""

    __slots__ = ("_options",)

    def __init__(self, title: str | None, options: Callable[[], Sequence[MenuItem]]) -> None:
        super().__init__(title, options())
        self._options: Callable[[], Sequence[MenuItem]] = options

    def enter(self) -> None:
        items = tuple(self._options())
        if not items:
            raise ValueError("a menu needs at least one option")
        if items != self._items:
            self._items = items
            self._panel = None  # made again on the next draw, with these options
        super().enter()


def key_symbol(key: int) -> str:
    """The symbol of the codes' alphabet a key stands for: its letter, or one symbol for any other
    key. pygame names a letter key by the letter the keyboard's layout puts on it."""
    name = pygame.key.name(key)
    return name if len(name) == 1 and name in ALPHABET else OTHER_KEY


class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake.
    Every key also goes to the NDFA of the codes (P5 pp.11-13; #40), and the menu still does what
    the key does: no code has W or S, the letters that move the choice. A code recognised does what
    `codes` says for it, sounds, and a line under the menu says which one it was, until the menu is
    left. Each visit starts with no code typed (P5 p.19)."""

    __slots__ = ("_codes", "_unlock", "_notice")

    def __init__(self, codes: Mapping[str, Callable[[], None]] | None = None) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))
        self._unlock: dict[str, Callable[[], None]] = dict(codes or {})
        self._codes: CodeRecogniser = CodeRecogniser(self._unlock)
        self._notice: MenuPanel | None = None  # the line of the last code recognised on this visit

    @property
    def notice(self) -> MenuPanel | None:
        """The line under the menu that says the last code recognised on this visit, if any."""
        return self._notice

    def enter(self) -> None:
        super().enter()
        self._codes.reset()
        self._notice = None

    def key_down(self, key: int) -> FlowEvent | None:
        for code in self._codes.read(key_symbol(key)):
            self._unlock[code]()
            interface_sound(Sound.CODE_ACCEPTED)
            self._notice = MenuPanel(None, (CODE_NOTICE.format(code.upper()),), choices=0)
        return super().key_down(key)

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self._notice is not None and self._panel is not None:
            menu = self._panel.node
            draw_panel(surface, self._notice, menu.offset[1] + menu.size[1] + LINE_GAP)

    def back(self) -> FlowEvent | None:
        quit_line = len(self._items) - 1  # "Sair", the last option
        if self._chosen != quit_line:
            self._chosen = quit_line
            interface_sound(Sound.MENU_MOVE)  # the choice moved; nothing went back
        return None


class RoomNetwork(Protocol):
    """What a room's screen needs from its part of the network: the frame's time, and the end."""

    def update(self, frame_ns: int) -> None: ...

    def close(self) -> None: ...


class PanelScreen(Screen, ABC):
    """A screen with no menu: a title, a few lines, and a last one that says how to leave, on the
    menus' panel. Esc goes back. Each subclass says what the lines are (`_text`) and when they
    changed (`_version`); the panel is made again only then. A subclass whose first lines can be
    chosen says how many (`_choices`) and which one is (`_chosen_line`); the panel has those lines
    in both colours, so moving the choice renders nothing."""

    __slots__ = ("_title", "_hint", "_panel", "_shown")

    def __init__(self, title: str, hint: str = BACK_HINT) -> None:
        self._title: str = title
        self._hint: str = hint
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._panel = None

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        return None

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_background(surface)
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = MenuPanel(self._title, (*self._text(), self._hint), self._choices())
            self._shown = version
        self._panel.choose(self._chosen_line())
        draw_panel(surface, self._panel, centred(surface.get_height(), self._panel.node.size[1]))

    @abstractmethod
    def _text(self) -> Sequence[str]:
        """The lines, above the one that says how to leave."""

    def _version(self) -> int:
        """A number that changes when `_text` or `_choices` would; they never change, unless a
        subclass says otherwise."""
        return 0

    def _choices(self) -> int:
        """How many of the first lines can be chosen: none, unless a subclass says otherwise."""
        return 0

    def _chosen_line(self) -> int:
        """Which of the lines that can be chosen is; always below `_choices`, or 0 with none."""
        return 0


class RoomScreen[N: RoomNetwork](PanelScreen):
    """A screen with the network on only while it is on: `enter` opens it and `exit` closes it (P5
    p.19), so leaving by Esc or by closing the window never leaves a socket open. If the network
    does not open, or fails later, the screen says there is none. Each subclass says what the
    network shows (`_lines`)."""

    __slots__ = ("_open", "_network")

    def __init__(self, title: str, open_network: Callable[[], N]) -> None:
        super().__init__(title)
        self._open: Callable[[], N] = open_network
        self._network: N | None = None  # None off this screen, or with no network

    @property
    def network(self) -> N | None:
        """The open part of the network, or None off this screen or with no network."""
        return self._network

    def enter(self) -> None:
        super().enter()
        try:
            self._network = self._open()
        except OSError:
            self._network = None

    def exit(self) -> None:
        if self._network is not None:
            self._network.close()
            self._network = None

    def update(self, frame_ns: int) -> FlowEvent | None:
        if self._network is not None:
            try:
                self._network.update(frame_ns)
            except OSError:
                self._fail()
        return None

    def _fail(self) -> None:
        """The network failed: all this screen opened is closed, and the panel says so."""
        self.exit()
        self._panel = None

    def _text(self) -> Sequence[str]:
        return NO_NETWORK if self._network is None else self._lines(self._network)

    @abstractmethod
    def _lines(self, network: N) -> Sequence[str]:
        """What the open network shows, above the line that says how to leave."""


class HostRoomScreen(RoomScreen[RoomAnnouncer]):
    """The "Criar sala" screen: this PC announces its room while the screen is on (ADR 0028), and
    listens for the guest (ADR 0029). It shows the minigame and this PC's IP, which the other
    player sees next to the room in their list. The accept is read once per frame. The guest that
    connects has the lobby's deadline to say who it is: if it does, the flow moves to the lobby,
    and one that stays silent, or is not this game, is dropped, and the room listens again. Leaving
    the screen closes the listener, and a room that is full is no longer announced."""

    __slots__ = ("_listen", "_listener", "_session", "_taken")

    def __init__(
        self, open_announcer: Callable[[], RoomAnnouncer], listen: Callable[[], Listener], session: RoomSession
    ) -> None:
        super().__init__(HOST_TITLE, open_announcer)
        self._listen: Callable[[], Listener] = listen
        self._listener: Listener | None = None  # None off this screen, and while a guest is joining
        self._session: RoomSession = session
        self._taken: bool = False  # the lobby's port is in use: another game on this PC has a room

    def enter(self) -> None:
        super().enter()
        self._taken = False
        if self.network is not None:
            self._start_listening()

    def exit(self) -> None:
        super().exit()
        if self._listener is not None:
            self._listener.close()
            self._listener = None
        if not self._session.joined:
            self._session.leave()  # a guest that never said who it is; a joined one goes on to the lobby

    def update(self, frame_ns: int) -> FlowEvent | None:
        super().update(frame_ns)
        if self._session.lobby is not None:
            return self._greet(frame_ns)
        if self._listener is not None:
            link = self._listener.accept()
            if link is not None:
                self._listener = None  # it closed on the accept: one guest per room
                try:
                    # The lobby's first update is the next frame's: most of this frame went by
                    # before the connection was there, and must not count for the guest's deadline.
                    self._session.host(link)
                except OSError:  # no UDP port to give the guest: this PC's network is gone
                    self._fail()
        return None

    def _greet(self, frame_ns: int) -> FlowEvent | None:
        """A guest is connected: one frame of its deadline to say who it is. One that is gone by the
        end of the frame, even if it said who it was, never opens the lobby."""
        self._session.update(frame_ns)
        if self._session.joined:
            return FlowEvent.JOINED
        if self._session.ended is not None:  # silent, gone, or not this game: the room takes another guest
            self._session.leave()
            self._start_listening()
        return None

    def _start_listening(self) -> None:
        try:
            self._listener = self._listen()
        except OSError:  # the lobby's port is taken (ADR 0029: one host per PC)
            self._fail()  # nobody could join, so the room is not announced either
            self._taken = True

    def _text(self) -> Sequence[str]:
        return ROOM_TAKEN if self._taken else super()._text()

    def _lines(self, network: RoomAnnouncer) -> Sequence[str]:
        addresses = network.addresses[:MAX_ADDRESSES_SHOWN]
        return [MINIGAME_NAMES[network.minigame], WAITING, *(f"Este PC: {ip}" for ip in addresses)]


class FindRoomScreen(RoomScreen[RoomFinder]):
    """The "Procurar sala" screen: the rooms heard, each with its minigame and its host's IP, in
    the order they were first heard. Up and down move the choice among the rooms shown, and Enter
    joins the chosen one: the connection starts, and the flow moves on to wait for it (ADR 0029).
    The choice is kept as the room's IP, so it stays on its room when another leaves the list."""

    __slots__ = ("_session", "_chosen_ip")

    def __init__(self, open_finder: Callable[[], RoomFinder], session: RoomSession) -> None:
        super().__init__(FIND_TITLE, open_finder)
        self._session: RoomSession = session
        self._chosen_ip: str | None = None  # None, or a room no longer shown: the first room is chosen

    def key_down(self, key: int) -> FlowEvent | None:
        if self._choices():
            if key in UP_KEYS or key in DOWN_KEYS:
                if self._choices() > 1:  # with one room the choice stays, so it says nothing
                    self._choose(self._chosen_line() + (-1 if key in UP_KEYS else 1))
                    interface_sound(Sound.MENU_MOVE)
            elif key in CONFIRM_KEYS:
                interface_sound(Sound.MENU_CONFIRM)
                return self._join()
        return super().key_down(key)

    def _choose(self, line: int) -> None:
        self._chosen_ip = self._rooms()[line % self._choices()].ip

    def _join(self) -> FlowEvent | None:
        try:
            self._session.join(self._rooms()[self._chosen_line()].ip)
        except OSError:  # no UDP port, or no socket to connect with: this PC's network is gone
            self._fail()
            return None
        return FlowEvent.JOIN

    def _rooms(self) -> tuple[Room, ...]:
        return () if self._network is None else self._network.rooms

    def _choices(self) -> int:
        return min(len(self._rooms()), MAX_ROOMS_SHOWN)

    def _chosen_line(self) -> int:
        rooms = self._rooms()
        for line in range(self._choices()):
            if rooms[line].ip == self._chosen_ip:
                return line
        return 0

    def _lines(self, network: RoomFinder) -> Sequence[str]:
        rooms = network.rooms
        if not rooms:
            return (SEARCHING,)
        lines = [f"{MINIGAME_NAMES[room.minigame]} · {room.ip}" for room in rooms[:MAX_ROOMS_SHOWN]]
        if len(rooms) > MAX_ROOMS_SHOWN:
            lines.append(f"e mais {len(rooms) - MAX_ROOMS_SHOWN}")
        return lines

    def _version(self) -> int:
        return 0 if self._network is None else self._network.version


class JoiningScreen(PanelScreen):
    """Guest side, between picking a room and its lobby: the link connects and the two PCs say who
    they are, each step with its deadline (ADR 0029). If the room cannot be joined, the screen says
    so. Esc gives up and goes back to the list; leaving before the two know each other ends the
    connection under way."""

    __slots__ = ("_session",)

    def __init__(self, session: RoomSession) -> None:
        super().__init__(JOIN_TITLE)
        self._session: RoomSession = session

    def exit(self) -> None:
        if not self._session.joined:
            self._session.leave()

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._session.update(frame_ns)
        return FlowEvent.JOINED if self._session.joined else None

    def _text(self) -> Sequence[str]:
        return (JOINING,) if self._session.ended is None else JOIN_FAILED

    def _version(self) -> int:
        return 0 if self._session.ended is None else 1


class LobbyScreen(PanelScreen):
    """The room, once the two PCs know each other (ADR 0029): the minigame, and whether each player
    said yes. Enter is this player's yes, and it is not taken back; the host starts the match once
    it has both, and the flow goes to it. Esc leaves the room, and the other side is told. If the
    other player leaves, or the connection falls, here or later in a match, the screen says which:
    a room that ends lands here, wherever it ends (ADR 0032). Once a match starts, no more keys of
    the lobby are read: a second yes in the same frame would already be the yes to the rematch."""

    __slots__ = ("_session", "_match", "_changes")

    def __init__(self, session: RoomSession, match: RoomMatchScreen[Any]) -> None:
        super().__init__(LOBBY_TITLE, LOBBY_HINT)
        self._session: RoomSession = session
        self._match: RoomMatchScreen[Any] = match  # makes the match the lobby starts
        self._changes: int = 0  # goes up when the lines may have changed

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()  # every way out of a room leaves it, or the link stays open
            return FlowEvent.BACK
        if key in CONFIRM_KEYS and not self._match.start_pending():
            lobby = self._session.lobby
            if self._session.joined and lobby is not None and not lobby.local_ready:
                interface_sound(Sound.MENU_CONFIRM)  # a new yes; a second one, or one to a room that ended, says nothing
            self._session.ready()
            self._changes += 1
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The host's own yes may start the match inside `ready`, the guest's start comes here, and
        either way the match is made before the flow moves to it (ADR 0024)."""
        if self._session.update(frame_ns):
            self._changes += 1
        return FlowEvent.STARTED if self._match.follow_lobby() else None

    def _text(self) -> Sequence[str]:
        lobby = self._session.lobby
        if self._session.ended is LobbyEvent.OTHER_LEFT:
            return (OTHER_LEFT,)
        if lobby is None or lobby.minigame is None or self._session.ended is not None:
            return (CONNECTION_LOST,)  # no room that is open and joined: there is nobody on the other side
        name = MINIGAME_NAMES[lobby.minigame]
        return (
            name,
            YOU_READY if lobby.local_ready else YOU_WAITING,
            OTHER_READY if lobby.remote_ready else OTHER_WAITING,
        )

    def _version(self) -> int:
        return self._changes


class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


class MatchSounds[S](Protocol):
    """How a minigame plays what happens in a match: it follows each match from its first state and
    hears every state of each frame, oldest first, so a frame that ran two ticks misses neither
    (ADR 0056)."""

    def start(self, first: S) -> None: ...

    def hear(self, states: Sequence[S]) -> None: ...


class Silent:
    """The sounds of a match screen built without any, as the tests that do not listen: nothing to
    follow, nothing to play. A Null Object, as the null audio service: from the Service Locator
    chapter of the book P4 follows (Nystrom), not from the slides. The goal and the end still
    sound, from the game events."""

    __slots__ = ()

    def start(self, first: object) -> None:
        """Nothing to follow."""

    def hear(self, states: Sequence[object]) -> None:
        """Nothing to play."""


SILENT: Silent = Silent()


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]


class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here. The
    match's goals and end go out as game events (ADR 0033): the end moves the flow, through whoever
    hears it, and the HUD hears the goals while the match is on screen, from `enter` to `exit`. The
    rest of what happens in it, the minigame's `sounds` hear from the states of each frame."""

    __slots__ = (
        "_keyboard", "_make_match", "_renderer", "_hud", "_events", "_match_events", "_is_down", "_sounds", "_match",
    )

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        sounds: MatchSounds[S] = SILENT,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._match: GameLoop[S] | None = None

    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        match = self._make_match(self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024), and
        have the HUD hear the goals. Whoever subscribes unsubscribes (P7 p.25): `exit` does."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._hud.goal)

    def exit(self) -> None:
        """Stop the clock, let go of every key and stop the HUD hearing goals, whether to the
        pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._hud.goal)

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The match's frame, then what changed in it goes out as game events (P7 p.3), and its
        states to the sounds. The screen says nothing to the flow: the end reaches it as an event,
        at the start of the next frame."""
        loop = self._loop()
        loop.advance(frame_ns)
        self._match_events.watch(loop.current)
        self._sounds.hear(loop.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end

    def _loop(self) -> GameLoop[S]:
        if self._match is None:
            raise RuntimeError("no match: the option that leads here must call new_match first")
        return self._match


class PauseScreen(MenuScreen):
    """The pause, over the stopped match, darkened. It has only the options that do something in
    M1: "Opções" comes in when there is something in it. Esc goes back, that is, to the match."""

    __slots__ = ("_under", "_dim")

    def __init__(self, under: Screen) -> None:
        super().__init__("PAUSA", (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
            MenuItem("Sair", FlowEvent.QUIT),
        ))
        self._under: Screen = under
        self._dim: pygame.Surface | None = None  # made on the first draw, at the window's size

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if self._dim is None or self._dim.get_size() != surface.get_size():
            self._dim = pygame.Surface(surface.get_size())  # black, as every new surface
            self._dim.set_alpha(DIM_ALPHA)
        surface.blit(self._dim, (0, 0))


class MatchOverScreen(MenuScreen):
    """The end of a match, over its last frame, where the HUD shows who won. It comes without the
    player asking for it, so for a moment it ignores the keys: a key meant for the match must not
    choose for the player. Until then it shows no options either, so every option on screen takes
    keys. Esc goes back, to the main menu."""

    __slots__ = ("_under", "_shown_ns")

    def __init__(self, under: Screen, rematch: Callable[[], None]) -> None:
        super().__init__(None, (
            MenuItem("Revanche", FlowEvent.REMATCH, rematch),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
        ))
        self._under: Screen = under
        self._shown_ns: int = 0

    def enter(self) -> None:
        super().enter()
        self._shown_ns = 0

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return None

    def key_down(self, key: int) -> FlowEvent | None:
        return super().key_down(key) if self._ready() else None

    def draw(self, surface: pygame.Surface) -> None:
        if self._ready():
            super().draw(surface)
        else:
            self._draw_under(surface)  # the result alone, until the options take keys

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        return surface.get_height() // 2 + END_MENU_OFFSET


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
