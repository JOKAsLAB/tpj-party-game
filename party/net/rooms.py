"""Rooms announced over multicast (P8 pp.4, 10, 13, 18-20): the host says, twice a second, that it
has a room and for which minigame; the other PC listens to the group and lists the rooms it hears,
with the host's IP read from each datagram, so nobody types an IP (ADR 0028)."""

import socket
import struct
from collections.abc import Buffer, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.state import MinigameId
from party.net.lobby import VERSION  # one version for the whole protocol: rooms of another are ignored

GROUP: str = "239.255.42.99"  # class D (P8 p.4), in the local scope 239.255.0.0/16 (RFC 2365)
PORT: int = 50000
TTL: int = 1  # the first router drops the announcement, so it stays on this network (P8 p.10)
ANY_INTERFACE: str = "0.0.0.0"  # the system picks the network card; only when the PC lists none
MAGIC: bytes = b"TPJR"  # first in every announcement: datagrams of other programs are ignored
ANNOUNCEMENT: struct.Struct = struct.Struct("!4sBB")  # magic, version, minigame: 6 bytes
MAX_DATAGRAM: int = 65535  # bytes: no UDP datagram is bigger, so none fails to fit the buffer
MAX_READS_PER_FRAME: int = 32  # a flood on the port cannot hold the loop; the rest waits a frame
ANNOUNCE_INTERVAL_NS: int = NANOSECONDS_PER_SECOND // 2
ROOM_TIMEOUT_NS: int = 5 * NANOSECONDS_PER_SECOND  # above the 3 s gap seen on the hotspot (ADR 0007)


def pack_announcement(minigame: MinigameId) -> bytes:
    """The announcement of a room for `minigame`, in network byte order (P8 p.20: binary)."""
    return ANNOUNCEMENT.pack(MAGIC, VERSION, minigame)


def unpack_announcement(datagram: Buffer) -> MinigameId:
    """The minigame of a room announcement. ValueError if the datagram is not one, or comes from
    another version of the game."""
    if memoryview(datagram).nbytes != ANNOUNCEMENT.size:
        raise ValueError(f"an announcement has {ANNOUNCEMENT.size} bytes")
    magic, version, minigame = ANNOUNCEMENT.unpack(datagram)
    if magic != MAGIC:
        raise ValueError("not a room announcement")
    if version != VERSION:
        raise ValueError(f"announcement of version {version}, this game speaks {VERSION}")
    return MinigameId(minigame)  # ValueError for a minigame this game does not have


@dataclass(frozen=True, slots=True)
class Room:
    """A room heard on the network: where its host is, and what it plays."""

    ip: str
    minigame: MinigameId


class RoomList:
    """The rooms heard lately, in the order they were first heard, so a line never jumps on screen.
    Pure: the time is the sum of the frames it is given, so tests move it without waiting. A room
    silent for ROOM_TIMEOUT_NS leaves the list: its host closed it or went away. One room per IP,
    since a PC hosts one room at a time."""

    __slots__ = ("_heard", "_now_ns", "_rooms", "version")

    def __init__(self) -> None:
        self._heard: dict[str, tuple[MinigameId, int]] = {}  # IP -> (minigame, when last heard)
        self._now_ns: int = 0
        self._rooms: tuple[Room, ...] = ()
        self.version: int = 0  # goes up when the list changes, so the screen renders it only then

    @property
    def rooms(self) -> tuple[Room, ...]:
        return self._rooms

    def heard(self, ip: str, minigame: MinigameId) -> None:
        """An announcement came from `ip`: a new room, or one still there."""
        before = self._heard.get(ip)
        self._heard[ip] = (minigame, self._now_ns)  # an IP already there keeps its place
        if before is None or before[0] is not minigame:
            self._changed()

    def advance(self, elapsed_ns: int) -> None:
        """A frame's time went by: what is heard next was heard at the frame's end."""
        self._now_ns += elapsed_ns

    def drop_silent(self) -> None:
        """The rooms silent for ROOM_TIMEOUT_NS leave the list."""
        silent = [ip for ip, (_, heard_ns) in self._heard.items() if self._now_ns - heard_ns >= ROOM_TIMEOUT_NS]
        for ip in silent:
            del self._heard[ip]
        if silent:
            self._changed()

    def _changed(self) -> None:
        self._rooms = tuple(Room(ip, minigame) for ip, (minigame, _) in self._heard.items())
        self.version += 1


class DatagramSocket(Protocol):
    """What the announcer and the finder use of a UDP socket, so the tests can give them one that
    never touches the network."""

    def setsockopt(self, level: int, option: int, value: int | bytes, /) -> None: ...

    def setblocking(self, flag: bool, /) -> None: ...

    def bind(self, address: tuple[str, int], /) -> None: ...

    def sendto(self, data: bytes, address: tuple[str, int], /) -> int: ...

    def recvfrom_into(self, buffer: bytearray, /) -> tuple[int, Any]: ...

    def close(self) -> None: ...


def local_addresses() -> tuple[str, ...]:
    """The IPv4 address of each network card of this PC, loopback left out. A PC with WSL, Hyper-V
    or a VPN has virtual cards, and the system may send multicast through one of them."""
    return tuple(ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127."))


def _interfaces(addresses: Sequence[str]) -> tuple[bytes, ...]:
    """The cards to announce or listen on, packed once: all of them, or the system's choice."""
    return tuple(socket.inet_aton(ip) for ip in (addresses or (ANY_INTERFACE,)))


class RoomAnnouncer:
    """Host side: one multicast datagram every ANNOUNCE_INTERVAL_NS, through every network card,
    so it reaches the other PC whichever card shares its network (P8 pp.13 and 19). UDP, because
    TCP cannot multicast (P8 p.11). Wi-Fi loses multicast, so it never stops announcing while the
    room is open (ADR 0007). The socket does not block: `update` runs once per frame, in the game
    loop, with no thread."""

    __slots__ = ("_sock", "_datagram", "_interfaces", "_due_ns", "minigame", "addresses")

    def __init__(self, minigame: MinigameId, sock: DatagramSocket, addresses: Sequence[str]) -> None:
        self.minigame: MinigameId = minigame
        self.addresses: tuple[str, ...] = tuple(addresses)  # this PC's IPs, for the screen
        self._sock: DatagramSocket = sock
        self._datagram: bytes = pack_announcement(minigame)
        self._interfaces: tuple[bytes, ...] = _interfaces(addresses)
        self._due_ns: int = 0  # the first update announces at once
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, TTL)
        sock.setblocking(False)

    def update(self, frame_ns: int) -> None:
        """A frame went by; announce if it is time. After a long frame it announces once, not once
        for every interval missed. Every card gets the datagram: a card that takes it may lead to a
        virtual network, where the other PC is not. OSError if no card could send: no network."""
        self._due_ns -= frame_ns
        if self._due_ns > 0:
            return
        self._due_ns = ANNOUNCE_INTERVAL_NS
        working = False  # whether some card is up
        failure: OSError | None = None
        for interface in self._interfaces:
            try:
                self._sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
                self._sock.sendto(self._datagram, (GROUP, PORT))
            except BlockingIOError:  # the system's buffer is full: the card is up, the next one goes
                working = True
            except OSError as error:  # this card is down, as a VPN that is off; the others may work
                failure = error
            else:
                working = True
        if not working and failure is not None:
            raise failure

    def close(self) -> None:
        self._sock.close()


class RoomFinder:
    """Guest side: joins the group on every network card and reads, once per frame and without
    blocking, the announcements that arrived meanwhile (P8 p.18). The host's IP comes from the
    datagram itself. Binds to the port with no address: binding to the group's address fails on
    Windows (WinError 10049)."""

    __slots__ = ("_sock", "_buffer", "_view", "_list", "ignored")

    def __init__(self, sock: DatagramSocket, addresses: Sequence[str]) -> None:
        self._sock: DatagramSocket = sock
        self._buffer: bytearray = bytearray(MAX_DATAGRAM)  # reused by every read
        self._view: memoryview = memoryview(self._buffer)
        self._list: RoomList = RoomList()
        self.ignored: int = 0  # datagrams on the port that were not our announcements
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # two games on one PC can both listen
        sock.bind(("", PORT))
        group = socket.inet_aton(GROUP)
        failure: OSError | None = None
        joined = False
        for interface in _interfaces(addresses):
            try:
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group + interface)
                joined = True
            except OSError as error:
                failure = error
        if not joined and failure is not None:
            raise failure
        sock.setblocking(False)

    @property
    def rooms(self) -> tuple[Room, ...]:
        return self._list.rooms

    @property
    def version(self) -> int:
        """Goes up each time the rooms change."""
        return self._list.version

    def update(self, frame_ns: int) -> None:
        """The frame's time goes by, then what arrived is read as heard now, and only then do the
        silent rooms leave: after a frame longer than the timeout (a dragged window, a breakpoint)
        the rooms still announcing keep their places. OSError if the network fails."""
        self._list.advance(frame_ns)
        for _ in range(MAX_READS_PER_FRAME):
            try:
                size, (ip, _) = self._sock.recvfrom_into(self._buffer)
            except BlockingIOError:
                break  # nothing more for now
            try:
                minigame = unpack_announcement(self._view[:size])
            except ValueError:
                self.ignored += 1
                continue
            self._list.heard(ip, minigame)
        self._list.drop_silent()

    def close(self) -> None:
        self._sock.close()


def open_announcer(minigame: MinigameId) -> RoomAnnouncer:
    """A host's announcer on a new UDP socket. OSError if the system refuses the socket."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return RoomAnnouncer(minigame, sock, local_addresses())
    except OSError:
        sock.close()
        raise


def open_finder() -> RoomFinder:
    """A guest's finder on a new UDP socket. OSError if it cannot listen to the group."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return RoomFinder(sock, local_addresses())
    except OSError:
        sock.close()
        raise
