"""The screens of a room before its match: creating one, finding one, joining one, and the lobby
(ADR 0029, ADR 0030). None has a menu: each shows a title and a few lines on the menus' panel."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from typing import Any, Protocol

import pygame

from party.core.flow import FlowEvent
from party.core.keyboard import BACK_KEY
from party.core.services import Sound
from party.net.lobby import LobbyEvent
from party.net.rooms import Room, RoomAnnouncer, RoomFinder
from party.net.session import Listener, RoomSession
from party.screens.menu_panel import MenuPanel, draw_panel
from party.screens.room_match import RoomMatchScreen
from party.screens.screen import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS, Screen, draw_menu_background, interface_sound
from party.screens.texts import (
    BACK_HINT,
    CONNECTION_LOST,
    FIND_TITLE,
    HOST_TITLE,
    JOIN_FAILED,
    JOIN_TITLE,
    JOINING,
    LOBBY_HINT,
    LOBBY_TITLE,
    MINIGAME_NAMES,
    NO_NETWORK,
    OTHER_LEFT,
    OTHER_READY,
    OTHER_WAITING,
    ROOM_TAKEN,
    SEARCHING,
    WAITING,
    YOU_READY,
    YOU_WAITING,
)
from party.ui.panel import centred

MAX_ROOMS_SHOWN: int = 6  # rooms listed at most; with more, a line says how many are left out
MAX_ADDRESSES_SHOWN: int = 3  # this PC's IPs on the host's screen, one per line: Wi-Fi and a few virtual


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
