"""The room this PC is in (ADR 0029): its side of the lobby, over the TCP link, and the UDP port
where it takes the other PC's datagrams. Pure Python, with no socket: the link and the port are
handed in, so the screens that use a room are tested without the network."""

from collections.abc import Callable, Sequence
from typing import Protocol

from party.core.state import MinigameId
from party.net.link import ANY_ADDRESS
from party.net.lobby import GuestLobby, HostLobby, Link, Lobby, LobbyEvent, MatchNumbers

# The events after which the lobby is closed, and the room is over for this PC.
ENDINGS: frozenset[LobbyEvent] = frozenset({LobbyEvent.OTHER_LEFT, LobbyEvent.CONNECTION_LOST, LobbyEvent.FAILED})


class DatagramPort(Protocol):
    """A UDP port of this PC, open for as long as the room: the lobby tells the other PC its
    number, and the match's datagrams go out and come in through it (ADR 0026, ADR 0031)."""

    @property
    def port(self) -> int: ...

    def aim(self, peer: tuple[str, int]) -> None: ...

    def send(self, datagram: bytes) -> None: ...

    def receive(self) -> Sequence[bytes]: ...

    def close(self) -> None: ...


class PeerLink(Link, Protocol):
    """The lobby's connection, as the host gets it: it also knows the guest's IP, where the match's
    datagrams will come from, and the IP of this PC that the guest dialled, where the host's must
    leave from (ADR 0031)."""

    @property
    def peer_ip(self) -> str: ...

    @property
    def local_ip(self) -> str: ...


class Listener(Protocol):
    """Host side: what waits for the guest's connection, read once per frame (ADR 0029)."""

    def accept(self) -> PeerLink | None: ...

    def close(self) -> None: ...


class RoomSession:
    """The room this PC is in, if any: its side of the lobby and its UDP port, from the connection
    until this PC leaves. One object lives as long as the game and is handed to every screen of a
    room, so they all see the same lobby with no global to reach for, as the rooms' network is
    handed to its screens (ADR 0028). It keeps the game's match numbers, which go from room to
    room, and why the room ended, since the screen that shows it may not be the one that read it.
    Once the two know each other, the UDP port is aimed at the other PC, and the match takes it
    from here (ADR 0031)."""

    __slots__ = ("_minigame", "_numbers", "_open_port", "_connect", "_lobby", "_port", "_ended", "_peer_ip", "_hosting")

    def __init__(
        self,
        minigame: MinigameId,
        numbers: MatchNumbers,
        open_port: Callable[[str], DatagramPort],
        connect: Callable[[str], Link],
    ) -> None:
        self._minigame: MinigameId = minigame  # what this PC's rooms play
        self._numbers: MatchNumbers = numbers
        self._open_port: Callable[[str], DatagramPort] = open_port  # on the card with that IP, or on all
        self._connect: Callable[[str], Link] = connect
        self._lobby: Lobby | None = None  # None while this PC is in no room
        self._port: DatagramPort | None = None
        self._ended: LobbyEvent | None = None
        self._peer_ip: str = ""  # the other PC's IP, from the connection; empty in no room
        self._hosting: bool = False

    @property
    def port(self) -> DatagramPort | None:
        """The room's UDP port, aimed at the other PC once the two know each other; None in no
        room."""
        return self._port

    @property
    def hosting(self) -> bool:
        """Whether this PC hosts the room it is in, and so runs the match (ADR 0026); False in no
        room."""
        return self._hosting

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

    def choose(self, minigame: MinigameId) -> None:
        """What the next room this PC hosts plays: the minigame picked on the menu."""
        self._minigame = minigame

    @property
    def minigame(self) -> MinigameId:
        """What the room this PC hosts plays, or will."""
        return self._minigame

    def host(self, link: PeerLink) -> None:
        """Host side: a guest's connection was accepted, and it now has the lobby's deadline to say
        who it is. The UDP port binds to the IP the guest dialled: on a PC with two network cards
        on the same network, a port on every card could send from the other one, and the guest
        would throw the states away. OSError if this PC has no UDP port to give; the connection is
        then closed."""
        self.leave()
        try:
            port = self._open_port(link.local_ip)
        except OSError:
            link.close()
            raise
        self._port = port
        self._peer_ip = link.peer_ip
        self._hosting = True
        self._lobby = HostLobby(link, port.port, self._minigame, self._numbers)

    def join(self, ip: str) -> None:
        """Guest side: start connecting to the room hosted at `ip`. Returns at once; the updates
        report whether it got in. The UDP port takes every card: the way to the host is the same
        for the connection and the datagrams, so the system sends both from the same IP. OSError if
        this PC has no UDP port or no socket to connect with."""
        self.leave()
        port = self._open_port(ANY_ADDRESS)
        try:
            link = self._connect(ip)
        except OSError:
            port.close()
            raise
        self._port = port
        self._peer_ip = ip
        self._lobby = GuestLobby(link, port.port, self._numbers)

    def update(self, frame_ns: int) -> Sequence[LobbyEvent]:
        """Once per frame: what happened in the lobby since the last one; nothing in no room."""
        lobby = self._lobby
        return () if lobby is None else self._handle_events(lobby, lobby.update(frame_ns))

    def ready(self) -> Sequence[LobbyEvent]:
        """The local player said yes to the next match; nothing in no room."""
        lobby = self._lobby
        return () if lobby is None else self._handle_events(lobby, lobby.ready())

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
        self._peer_ip = ""
        self._hosting = False

    def lose(self) -> None:
        """The match heard nothing from the other PC for too long (ADR 0031): the room ends as if
        the connection fell, and the lobby closes without a word, so the other side, if it is
        still there, says the same. The UDP port stays until this PC leaves, as after any ending.
        In no room, or in one that already ended, it does nothing: the first reason stays."""
        lobby = self._lobby
        if lobby is None or lobby.closed:
            return
        lobby.drop()
        self._ended = LobbyEvent.CONNECTION_LOST

    def _handle_events(self, lobby: Lobby, events: Sequence[LobbyEvent]) -> Sequence[LobbyEvent]:
        """What the room does with the lobby's events, which it then hands on unchanged. Two things:
        an ending is kept, as why the room ended; JOINED aims the port, since the lobby has just
        learnt the other PC's UDP port, and the connection gave its IP."""
        for event in events:
            if event in ENDINGS:
                self._ended = event
            elif event is LobbyEvent.JOINED and self._port is not None and lobby.peer_udp_port is not None:
                self._port.aim((self._peer_ip, lobby.peer_udp_port))
        return events
