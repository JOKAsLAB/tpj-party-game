"""The lobby over TCP (P8 pp.14-17): once a room is picked, the guest connects to the host, the two
say who they are, and every match, the first and each rematch, starts only when both players said
yes (ADR 0029). Pure Python, with no socket: the connection is in `party.net.link`, so these rules
are tested without the network."""

import math
import random
import struct
from collections import deque
from abc import ABC, abstractmethod
from collections.abc import Buffer, Callable, Sequence
from dataclasses import dataclass
from enum import Enum, IntEnum, auto
from typing import Protocol

from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.state import MinigameId
from party.net.match import MATCH_NUMBERS

MAGIC: bytes = b"TPJL"  # first in the guest's first message: a connection from another program is dropped
# A guest of another version is dropped, since the two could not play together (3: the seed in
# Start; 4: the petanque's throws; 5: the petanque's hit bits; 6: the Pinta's and the petanque's
# event bits cut, ADR 0062).
VERSION: int = 6
MIN_PORT: int = 1  # port 0 means "any" to the system, so it is never where the other PC sends
MAX_PORT: int = 65535  # a port has 16 bits
NO_SEED: int = 0  # the seed of a match that draws nothing from one; a drawn seed is never it
MAX_SEED: int = 2**32 - 1  # a seed has 32 bits
# From the connection to the join. Connecting and one message took 60 to 277 ms on the hotspot
# (ADR 0007); 5 s, like the guest's connect, leave TCP room to resend a lost segment.
JOIN_TIMEOUT_NS: int = 5 * NANOSECONDS_PER_SECOND


class MessageType(IntEnum):
    """The first byte of every message: it says what the message is, and so how long it is."""

    JOIN = 1  # guest to host: who is connecting, and where it takes the host's datagrams
    WELCOME = 2  # host to guest: the guest is in; what the room plays, and where to send datagrams
    READY = 3  # both ways: this player said yes ("Começar", or "Revanche")
    START = 4  # host to guest: both said yes; the number and the seed of the match that begins
    LEAVE = 5  # both ways: this player left the room
    THROW = 6  # guest to host: the petanque's guest let go of a throw, with the aim and charge it saw


# One fixed layout per type, in network byte order, the type byte included (P8 p.20: binary).
JOIN: struct.Struct = struct.Struct("!B4sBH")  # type, magic, version, guest's UDP port: 8 bytes
WELCOME: struct.Struct = struct.Struct("!BBH")  # type, minigame, host's UDP port: 4 bytes
START: struct.Struct = struct.Struct("!BBI")  # type, match number, seed: 6 bytes
THROW: struct.Struct = struct.Struct("!BBff")  # type, match number, aim, charge: 10 bytes
ONLY_TYPE: struct.Struct = struct.Struct("!B")  # READY and LEAVE: the type says it all, 1 byte
SIZES: dict[int, int] = {
    MessageType.JOIN: JOIN.size,
    MessageType.WELCOME: WELCOME.size,
    MessageType.READY: ONLY_TYPE.size,
    MessageType.START: START.size,
    MessageType.LEAVE: ONLY_TYPE.size,
    MessageType.THROW: THROW.size,
}


def _check_port(port: int) -> None:
    if not MIN_PORT <= port <= MAX_PORT:
        raise ValueError(f"a UDP port must be in [{MIN_PORT}, {MAX_PORT}], got {port}")


def _check_match_number(number: int) -> None:
    if not 0 <= number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {number}")


@dataclass(frozen=True, slots=True)
class Join:
    """The guest's first message: the UDP port where it takes the host's states."""

    udp_port: int

    def __post_init__(self) -> None:
        _check_port(self.udp_port)


@dataclass(frozen=True, slots=True)
class Welcome:
    """The host's answer to a valid Join: what the room plays, and the UDP port where it takes
    the guest's commands."""

    minigame: MinigameId
    udp_port: int

    def __post_init__(self) -> None:
        _check_port(self.udp_port)


@dataclass(frozen=True, slots=True)
class Ready:
    """This player said yes to the next match."""


@dataclass(frozen=True, slots=True)
class Start:
    """Both said yes: the match begins, and all its datagrams start with this number (ADR 0026).
    The seed is the match's, the same on both PCs: the Pinta makes its arena from it, so only the
    seed travels, once, and never the arena (ADR 0046, ADR 0048)."""

    match_number: int
    seed: int = NO_SEED

    def __post_init__(self) -> None:
        _check_match_number(self.match_number)
        if not NO_SEED <= self.seed <= MAX_SEED:
            raise ValueError(f"a seed must be in [{NO_SEED}, {MAX_SEED}], got {self.seed}")


@dataclass(frozen=True, slots=True)
class Leave:
    """This player left the room."""


@dataclass(frozen=True, slots=True)
class Throw:
    """The petanque's guest let go of a throw in match `match_number`, with the aim (radians) and
    the charge (0 to 1) its screen showed. It goes by TCP, so it arrives once and whole, and the
    ball leaves the host as the guest saw it (ADR 0054)."""

    match_number: int
    aim: float
    charge: float

    def __post_init__(self) -> None:
        _check_match_number(self.match_number)
        if not math.isfinite(self.aim):
            raise ValueError(f"an aim must be a finite number, got {self.aim}")
        if not 0.0 <= self.charge <= 1.0:  # a NaN fails this too
            raise ValueError(f"a charge must be in [0, 1], got {self.charge}")


type Message = Join | Welcome | Ready | Start | Leave | Throw

READY_BYTES: bytes = ONLY_TYPE.pack(MessageType.READY)
LEAVE_BYTES: bytes = ONLY_TYPE.pack(MessageType.LEAVE)


def pack(message: Message) -> bytes:
    """The message in bytes, ready to send."""
    match message:
        case Join(udp_port):
            return JOIN.pack(MessageType.JOIN, MAGIC, VERSION, udp_port)
        case Welcome(minigame, udp_port):
            return WELCOME.pack(MessageType.WELCOME, minigame, udp_port)
        case Start(match_number, seed):
            return START.pack(MessageType.START, match_number, seed)
        case Throw(match_number, aim, charge):
            return THROW.pack(MessageType.THROW, match_number, aim, charge)
        case Ready():
            return READY_BYTES
        case Leave():
            return LEAVE_BYTES


def message_size(first_byte: int) -> int:
    """How many bytes the message that starts with `first_byte` has. ValueError if no message
    starts with it."""
    size = SIZES.get(first_byte)
    if size is None:
        raise ValueError(f"no message starts with byte {first_byte}")
    return size


def unpack_from(data: Buffer, offset: int) -> Message:
    """The message at `offset`, which must be whole there. ValueError if it is not one this
    version of the game sends: other magic, other version, a minigame or a port out of range."""
    kind = ONLY_TYPE.unpack_from(data, offset)[0]  # the type byte
    message_size(kind)  # an unknown type stops here
    if kind == MessageType.JOIN:
        _, magic, version, udp_port = JOIN.unpack_from(data, offset)
        if magic != MAGIC:
            raise ValueError("not a guest of this game")
        if version != VERSION:
            raise ValueError(f"guest of version {version}, this game speaks {VERSION}")
        return Join(udp_port)
    if kind == MessageType.WELCOME:
        _, minigame, udp_port = WELCOME.unpack_from(data, offset)
        return Welcome(MinigameId(minigame), udp_port)
    if kind == MessageType.START:
        _, match_number, seed = START.unpack_from(data, offset)
        return Start(match_number, seed)
    if kind == MessageType.THROW:
        _, match_number, aim, charge = THROW.unpack_from(data, offset)
        return Throw(match_number, aim, charge)
    return Ready() if kind == MessageType.READY else Leave()


class MessageReader:
    """TCP carries a stream of bytes, not of messages (P8 Expanded p.25: "a persistent session
    needs explicit message framing"): one recv can bring half a message, or two and a bit. The
    reader keeps what arrived and hands out only whole messages, in order; the first byte of each
    says how long it is. It never holds more than one message's bytes, so a peer cannot make it
    grow."""

    __slots__ = ("_pending",)

    def __init__(self) -> None:
        self._pending: bytearray = bytearray()  # the start of a message still incomplete

    def feed(self, data: Buffer) -> list[Message]:
        """The whole messages that `data` completes, oldest first. ValueError at the first one
        that is invalid: nothing after it can be trusted to start where a message starts."""
        pending = self._pending
        pending += data
        messages: list[Message] = []
        offset = 0
        while offset < len(pending):
            size = message_size(pending[offset])
            if len(pending) - offset < size:
                break  # the rest of this message comes in a later recv
            messages.append(unpack_from(pending, offset))
            offset += size
        del pending[:offset]
        return messages


class ThrowInbox:
    """The guest's throws the host's lobby took and the petanque has not yet: a queue the lobby
    fills, once a frame, and the simulation empties, a throw a tick, both in the game loop's thread
    (Event Queue, P4 pp.34-35). One lives as long as the room, and a new match empties it."""

    __slots__ = ("_throws",)

    def __init__(self) -> None:
        self._throws: deque[tuple[float, float]] = deque()

    def put(self, aim: float, charge: float) -> None:
        self._throws.append((aim, charge))

    def take(self) -> tuple[float, float] | None:
        """The oldest throw not yet taken, its aim and charge; None if there is none."""
        return self._throws.popleft() if self._throws else None

    def clear(self) -> None:
        self._throws.clear()


class LinkEvent(Enum):
    """What the connection reports besides the messages. Its thread queues them in the same queue,
    so they come in order with the messages (`party.net.link`)."""

    CONNECTED = auto()  # the guest's connect went through
    REFUSED = auto()  # the guest's connect failed: nobody listens there any more
    CLOSED = auto()  # the other side closed, the network fell, or a message was invalid


class Link(Protocol):
    """What a lobby uses of its connection, so the tests can give it one with no socket."""

    def send(self, message: Message) -> None: ...

    def poll(self) -> Sequence[Message | LinkEvent]: ...

    def close(self) -> None: ...


class LobbyEvent(Enum):
    """What the lobby tells its screen after each update or choice."""

    JOINED = auto()  # the two know each other: the lobby opens
    OTHER_READY = auto()  # the other player said yes
    STARTED = auto()  # both said yes: a match begins, with the number in `match_number`
    OTHER_LEFT = auto()  # the other player left the room, and said so
    CONNECTION_LOST = auto()  # after joining, the connection fell, or the other side broke the rules
    FAILED = auto()  # the room could not be joined: gone, taken, silent, or another version


class MatchNumbers:
    """This PC's match numbers: the game gives it a random first one, then each match gets one
    more, wrapping inside the byte of the datagrams' header. Two matches in a row never share a
    number, so a late datagram from the match before is told apart (ADR 0026). One object lives as
    long as the game and goes from room to room, on both sides: the host takes each number from it,
    and the guest moves it past each number the host starts. So after a match the two PCs' counters
    agree, and whichever hosts the next room, its first number comes after the last match the two
    played (ADR 0029)."""

    __slots__ = ("_next",)

    def __init__(self, first: int) -> None:
        _check_match_number(first)
        self._next: int = first

    def next(self) -> int:
        """Host side: the number of the match that begins."""
        number = self._next
        self.follow(number)
        return number

    def follow(self, number: int) -> None:
        """A match with `number` began on this PC, as host or guest: the next number this PC
        gives, if it hosts, comes after it."""
        self._next = (number + 1) % MATCH_NUMBERS


class Lobby(ABC):
    """One side of the lobby, over its link. It is a small machine of its own: connecting, then
    joined, where each side's yes is a flag until both are up and a match starts; from any state it
    ends when a side leaves, the connection falls, or, before joining, the other side stays silent
    too long (P8 p.15: a TCP connection has states). Each message is checked against that state
    before it changes anything (P8 Expanded p.42): one out of place means the other side is not
    this game, and the lobby ends. Runs in the game loop's thread only; the link's thread just
    queues (Event Queue, P4 pp.34-35)."""

    __slots__ = (
        "_link",
        "_numbers",
        "_events",
        "_update_events",
        "_waited_ns",
        "udp_port",
        "minigame",
        "peer_udp_port",
        "joined",
        "local_ready",
        "remote_ready",
        "match_number",
        "match_seed",
        "closed",
    )

    def __init__(self, link: Link, udp_port: int, minigame: MinigameId | None, numbers: MatchNumbers) -> None:
        _check_port(udp_port)
        self._link: Link = link
        self._numbers: MatchNumbers = numbers  # the game's one counter, which goes from room to room
        # Time since the connection, while the other side has not said who it is; None while the
        # clock is stopped: once joined, and on the guest until its connect goes through.
        self._waited_ns: int | None = 0
        self._update_events: list[LobbyEvent] = []  # reused by every update
        self._events: list[LobbyEvent] = self._update_events  # the list the call under way fills
        self.udp_port: int = udp_port  # where this PC takes the other's datagrams
        self.minigame: MinigameId | None = minigame  # what the room plays; the guest learns it on joining
        self.peer_udp_port: int | None = None  # where the other PC takes datagrams, once joined
        self.joined: bool = False
        self.local_ready: bool = False  # this player said yes to the next match
        self.remote_ready: bool = False  # the other player did
        self.match_number: int | None = None  # the number of the last match that started
        self.match_seed: int | None = None  # and its seed
        self.closed: bool = False

    def update(self, frame_ns: int) -> list[LobbyEvent]:
        """Once per frame: take what the link's thread queued since the last frame, in order, and
        answer it (P7 Expanded p.27: the loop applies a worker's result at a set point of the
        frame). Then the frame's time goes by: before joining, the other side has JOIN_TIMEOUT_NS
        from the connection to say who it is, and one that stays silent, as a program of another
        kind may, ends the lobby (P8 Expanded p.43: a timeout is a policy decision). What arrived
        is read first, so a long frame does not fail a join that came in time. And a frame counts
        only if the clock already ran when it began, so the frame in which the guest's connect went
        through takes nothing from the host's time. Returns what happened, in order, in a list that
        the next update reuses."""
        events = self._events = self._update_events
        events.clear()
        if self.closed:
            return events
        clock_ran = self._waited_ns is not None  # at the last update, or since the host's lobby was made
        for item in self._link.poll():
            if isinstance(item, LinkEvent):
                self._on_link(item)
            else:
                self._on_message(item)
            if self.closed:
                return events  # nothing after the end is read
        if clock_ran and self._waited_ns is not None:  # not joined in this frame
            self._waited_ns += frame_ns
            if self._waited_ns >= JOIN_TIMEOUT_NS:
                self._fall()
        return events

    def ready(self) -> list[LobbyEvent]:
        """The local player said yes. Before the lobby opens, after it ends, or a second time, it
        changes nothing. Returns what happened in a new list, so the list of the frame's update and
        that of an earlier yes stay as they were: a screen may hold several in one frame. A yes is a
        key press, not a frame, so the new list costs nothing that matters."""
        events: list[LobbyEvent] = []
        self._events = events
        if self.joined and not self.closed and not self.local_ready:
            self.local_ready = True
            if self._send(Ready()):  # the other side shows it
                self._after_ready()
        return events

    def leave(self) -> None:
        """The local player left: once joined, the other side is told, if the connection still
        works, and the link closes. Before joining nothing is sent: the guest's connect may still be
        under way, and a send would wait for it. The other side reads the end of the stream."""
        if self.closed:
            return
        if self.joined:
            try:
                self._link.send(Leave())
            except OSError:
                pass  # the connection already fell, so there is nobody to tell
        self._close()

    def drop(self) -> None:
        """The match heard nothing from the other PC for too long (ADR 0031): the link closes
        without a word. A `Leave` would tell the other side, if it is still there, that this player
        chose to go; without it, the other side reads the end of the stream, as for any fall, and
        says the connection fell. After the end it does nothing."""
        if not self.closed:
            self._close()

    def _on_link(self, event: LinkEvent) -> None:
        """Only the guest's link ever connects; any other report is the end of the connection."""
        self._fall()

    @abstractmethod
    def _on_message(self, message: Message) -> None:
        """Check one message against the state, then act on it."""

    def _after_ready(self) -> None:
        """What a side does once its own yes went out; the host checks whether both are in."""

    def _send(self, message: Message) -> bool:
        """Send, or end the lobby if the connection fell. Returns whether it went."""
        try:
            self._link.send(message)
        except OSError:
            self._fall()
            return False
        return True

    def _open(self, peer_udp_port: int) -> None:
        """The two know each other: the lobby opens."""
        self.peer_udp_port = peer_udp_port
        self.joined = True
        self._waited_ns = None  # from now on silence is normal: a player may take long to say yes
        self._events.append(LobbyEvent.JOINED)

    def _begin(self, match_number: int, seed: int) -> None:
        self.match_number = match_number
        self.match_seed = seed
        self.local_ready = self.remote_ready = False  # the next match needs two new yeses
        self._events.append(LobbyEvent.STARTED)

    def _other_left(self) -> None:
        """The other player said it left: the screen can say so, rather than that the network
        fell."""
        self._end(LobbyEvent.OTHER_LEFT)

    def _fall(self) -> None:
        """The other side is gone without a word, or is not this game: the lobby ends."""
        self._end(LobbyEvent.CONNECTION_LOST if self.joined else LobbyEvent.FAILED)

    def _end(self, event: LobbyEvent) -> None:
        self._events.append(event)
        self._close()

    def _close(self) -> None:
        self.closed = True
        self._link.close()


class HostLobby(Lobby):
    """The host's side, and the referee, since the host has the authority (ADR 0026): it lets the
    guest in, and starts each match, with a new number, once it has both yeses. Neither side
    decides alone, and the two never disagree on the number."""

    __slots__ = ("_room", "_draw_seed", "throws")

    def __init__(
        self, link: Link, udp_port: int, minigame: MinigameId, numbers: MatchNumbers,
        draw_seed: Callable[[], int] = lambda: random.randint(NO_SEED + 1, MAX_SEED),
    ) -> None:
        """Made once the guest's connection is accepted, so the clock of the join starts now.
        `draw_seed` gives each match its seed, at random unless a test says otherwise."""
        super().__init__(link, udp_port, minigame, numbers)
        self._room: MinigameId = minigame
        self._draw_seed: Callable[[], int] = draw_seed
        self.throws: ThrowInbox = ThrowInbox()  # the petanque's guest's throws, for the simulation

    def _on_message(self, message: Message) -> None:
        match message:
            case Join(udp_port) if not self.joined:
                if self._send(Welcome(self._room, self.udp_port)):
                    self._open(udp_port)
            case Ready() if self.joined and not self.remote_ready:
                self.remote_ready = True
                self._events.append(LobbyEvent.OTHER_READY)
                self._start_if_both()
            case Leave() if self.joined:
                self._other_left()
            case Throw(match_number, aim, charge) if self.joined and self.match_number is not None:
                if match_number == self.match_number:  # one of a match before is late, and harmless
                    self.throws.put(aim, charge)
            case _:  # out of place: the guest is not this game
                self._fall()

    def _after_ready(self) -> None:
        self._start_if_both()

    def _start_if_both(self) -> None:
        if self.local_ready and self.remote_ready:
            number, seed = self._numbers.next(), self._draw_seed()
            if self._send(Start(number, seed)):
                self.throws.clear()  # nothing of the match before carries into this one
                self._begin(number, seed)


class GuestLobby(Lobby):
    """The guest's side: it says who it is once connected, and starts a match only on the host's
    word, after both yeses, with a number other than the last one's. Each number it starts moves
    the game's counter past it, so if this PC hosts the next room, it does not repeat it."""

    __slots__ = ()

    def __init__(self, link: Link, udp_port: int, numbers: MatchNumbers) -> None:
        super().__init__(link, udp_port, None, numbers)
        self._waited_ns = None  # until connected, the link's connect has its own deadline

    def _on_link(self, event: LinkEvent) -> None:
        if event is LinkEvent.CONNECTED:
            self._waited_ns = 0  # from the next frame, the host has JOIN_TIMEOUT_NS to welcome it
            self._send(Join(self.udp_port))
        else:
            self._fall()

    def _on_message(self, message: Message) -> None:
        match message:
            case Welcome(minigame, udp_port) if not self.joined:
                self.minigame = minigame
                self._open(udp_port)
            case Ready() if self.joined and not self.remote_ready:
                self.remote_ready = True
                self._events.append(LobbyEvent.OTHER_READY)
            case Start(match_number, seed) if (
                self.local_ready and self.remote_ready and match_number != self.match_number
            ):
                self._numbers.follow(match_number)
                self._begin(match_number, seed)
            case Leave() if self.joined:
                self._other_left()
            case _:  # out of place, a Throw too, which only the guest sends: the host is not this game
                self._fall()

    def throw(self, aim: float, charge: float) -> None:
        """The petanque's player on this PC let go of a throw: tell the host, by TCP (ADR 0054).
        Outside a match, or after the room ended, it sends nothing."""
        if self.joined and not self.closed and self.match_number is not None:
            self._send(Throw(self.match_number, aim, charge))
