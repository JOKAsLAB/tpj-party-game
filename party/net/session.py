"""The room this PC is in (ADR 0029): its side of the lobby, over the TCP link, and the UDP port
where it takes the other PC's datagrams. Pure Python, with no socket: the link and the port are
handed in, so the screens that use a room are tested without the network."""

from collections.abc import Callable, Sequence
from typing import Protocol

from party.core.state import MinigameId
from party.net.lobby import GuestLobby, HostLobby, Link, Lobby, LobbyEvent, MatchNumbers

# The events after which the lobby is closed, and the room is over for this PC.
ENDINGS: frozenset[LobbyEvent] = frozenset({LobbyEvent.OTHER_LEFT, LobbyEvent.CONNECTION_LOST, LobbyEvent.FAILED})


class DatagramPort(Protocol):
    """A UDP port of this PC, open for as long as the room: the lobby tells the other PC its
    number, and the match's datagrams come in through it (ADR 0026)."""

    @property
    def port(self) -> int: ...

    def close(self) -> None: ...


class Listener(Protocol):
    """Host side: what waits for the guest's connection, read once per frame (ADR 0029)."""

    def accept(self) -> Link | None: ...

    def close(self) -> None: ...


class RoomSession:
    """The room this PC is in, if any: its side of the lobby and its UDP port, from the connection
    until this PC leaves. One object lives as long as the game and is handed to every screen of a
    room, so they all see the same lobby with no global to reach for, as the rooms' network is
    handed to its screens (ADR 0028). It keeps the game's match numbers, which go from room to
    room, and why the room ended, since the screen that shows it may not be the one that read it."""

    __slots__ = ("_minigame", "_numbers", "_open_port", "_connect", "_lobby", "_port", "_ended")

    def __init__(
        self,
        minigame: MinigameId,
        numbers: MatchNumbers,
        open_port: Callable[[], DatagramPort],
        connect: Callable[[str], Link],
    ) -> None:
        self._minigame: MinigameId = minigame  # what this PC's rooms play
        self._numbers: MatchNumbers = numbers
        self._open_port: Callable[[], DatagramPort] = open_port
        self._connect: Callable[[str], Link] = connect
        self._lobby: Lobby | None = None  # None while this PC is in no room
        self._port: DatagramPort | None = None
        self._ended: LobbyEvent | None = None

    @property
    def lobby(self) -> Lobby | None:
        """This PC's side of the lobby, or None in no room. It stays, closed, after the room ends,
        until this PC leaves."""
        return self._lobby

    @property
    def joined(self) -> bool:
        """Whether this PC is in a room where the two know each other and that has not ended."""
        return self._lobby is not None and self._lobby.joined and not self._lobby.closed

    @property
    def ended(self) -> LobbyEvent | None:
        """Why the room ended without this PC leaving it, or None if it did not."""
        return self._ended

    def host(self, link: Link) -> None:
        """Host side: a guest's connection was accepted, and it now has the lobby's deadline to say
        who it is. OSError if this PC has no UDP port to give; the connection is then closed."""
        self.leave()
        try:
            port = self._open_port()
        except OSError:
            link.close()
            raise
        self._port = port
        self._lobby = HostLobby(link, port.port, self._minigame, self._numbers)

    def join(self, ip: str) -> None:
        """Guest side: start connecting to the room hosted at `ip`. Returns at once; the updates
        report whether it got in. OSError if this PC has no UDP port or no socket to connect with."""
        self.leave()
        port = self._open_port()
        try:
            link = self._connect(ip)
        except OSError:
            port.close()
            raise
        self._port = port
        self._lobby = GuestLobby(link, port.port, self._numbers)

    def update(self, frame_ns: int) -> Sequence[LobbyEvent]:
        """Once per frame: what happened in the lobby since the last one; nothing in no room."""
        return () if self._lobby is None else self._keep(self._lobby.update(frame_ns))

    def ready(self) -> Sequence[LobbyEvent]:
        """The local player said yes to the next match; nothing in no room."""
        return () if self._lobby is None else self._keep(self._lobby.ready())

    def leave(self) -> None:
        """This PC leaves the room: the other side is told, if it can be, and the connection and the
        UDP port close. In no room it does nothing, so every way out of a room can call it."""
        if self._lobby is not None:
            self._lobby.leave()
            self._lobby = None
        if self._port is not None:
            self._port.close()
            self._port = None
        self._ended = None

    def _keep(self, events: Sequence[LobbyEvent]) -> Sequence[LobbyEvent]:
        for event in events:
            if event in ENDINGS:
                self._ended = event
        return events
