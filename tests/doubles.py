"""Test doubles shared by more than one test file: stand-ins that take a test, in one tick, to a
moment the real game takes minutes to reach, or that play the network without touching it."""

import socket
import struct
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from enum import IntFlag
from typing import Self

import pygame

from party.core.commands import PlayerIntent
from party.core.events import GameEvents
from party.core.images import SPARK_FRAME_COUNT, SPARK_FRAME_SIZE, SPARK_SCALES
from party.core.keyboard import KeyboardController
from party.core.loop import FixedStep, GameLoop
from party.core.services import Audio, Images, Sound, Spark
from party.core.state import BodyValue, Header, MinigameId, Outcome, ScoreKind, State
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.link import ANY_ADDRESS
from party.net.lobby import LinkEvent, Message, pack, unpack_from

ANY_CARD: str = "0.0.0.0"  # what a socket sends through before it is told a card
FIRST_UDP_PORT: int = 50200  # the first port a fake network gives; each one after is one more
SOME_PC_IP: str = "192.168.1.77"  # a fake PC's IP, where a test does not say another


class ShareEvent(IntFlag):
    NOTHING = 0


@dataclass(frozen=True, slots=True)
class ShareState(State[ShareEvent]):
    """The smallest state whose score is a share in percent, as the Pinta's area painted: a header
    and nothing else."""

    MINIGAME = MinigameId.PAINT  # any id will do: the tests send it only to themselves
    EVENT_BITS = 0
    BODY = struct.Struct("!")
    SCORE_KIND = ScoreKind.PERCENT

    def _body_values(self) -> tuple[BodyValue, ...]:
        return ()

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        return cls(header.tick, ShareEvent(header.events), header.score, header.outcome)


SHARE_START: ShareState = ShareState(0, ShareEvent(0), (0, 0), Outcome.PLAYING)


class WonAtOnce:
    """The hockey, with the left seat the winner from the first tick. It wraps the hockey instead
    of extending it, because the minigames' `update` is final (ADR 0021)."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        return replace(self._hockey.update(tick, intents, dt), outcome=Outcome.SEAT_0_WON)


def won_at_once(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """A match against the AI, made as `party.app` makes one, that the left seat wins on its first
    tick."""
    return GameLoop(WonAtOnce(), (keyboard, HockeyAI(seat=1)), FixedStep())


class EventQueue:
    """pygame's queue as a list, which needs no window: what `events` publishes waits in `posted`
    until a test hands it on. The list is emptied in place, never swapped for a new one, because
    `events` keeps the `append` of this one."""

    def __init__(self) -> None:
        self.posted: list[pygame.event.Event] = []
        self.events: GameEvents = GameEvents(self.posted.append)

    def take(self) -> list[pygame.event.Event]:
        """Every event waiting, oldest first, and the queue empty, as `pygame.event.get` gives them."""
        waiting = self.posted.copy()
        self.posted.clear()
        return waiting

    def deliver(self) -> None:
        """The window loop's first step: each game event waiting goes to its handlers (P7 p.13)."""
        for event in self.take():
            self.events.dispatch(event)


class RecordingAudio(Audio):
    """An audio provider that plays nothing and writes down each sound asked of it, in order, for a
    test to read."""

    __slots__ = ("played",)

    def __init__(self) -> None:
        self.played: list[Sound] = []

    def play(self, sound: Sound) -> None:
        self.played.append(sound)


STUB_BACKGROUND: tuple[int, int, int] = (40, 0, 40)  # the stub's colours: none is drawn by the game
STUB_AVATAR_COLOURS: tuple[tuple[int, int, int], tuple[int, int, int]] = ((0, 200, 0), (0, 0, 200))
STUB_AVATAR_SIZE: int = 48
STUB_SPARK_COLOURS: tuple[tuple[int, int, int], ...] = tuple(  # one per frame
    (250, 40 * index, 0) for index in range(SPARK_FRAME_COUNT)
)
STUB_SPARK_SIZES: dict[Spark, int] = {spark: round(SPARK_FRAME_SIZE * scale) for spark, scale in SPARK_SCALES.items()}


def _square(size: int, colour: tuple[int, int, int]) -> pygame.Surface:
    square = pygame.Surface((size, size), pygame.SRCALPHA)
    square.fill(colour)
    return square


class StubImages(Images):
    """An images provider with plain squares made in memory, each picture and each frame in a
    colour of its own, so a test tells by a pixel which one was drawn. It needs no window, which
    `load_images` does."""

    __slots__ = ("background", "avatars", "sparks")

    def __init__(self, size: tuple[int, int]) -> None:
        self.background: pygame.Surface = pygame.Surface(size)
        self.background.fill(STUB_BACKGROUND)
        self.avatars: tuple[pygame.Surface, ...] = tuple(_square(STUB_AVATAR_SIZE, c) for c in STUB_AVATAR_COLOURS)
        self.sparks: dict[Spark, tuple[pygame.Surface, ...]] = {
            spark: tuple(_square(side, colour) for colour in STUB_SPARK_COLOURS)
            for spark, side in STUB_SPARK_SIZES.items()
        }

    def menu_background(self) -> pygame.Surface | None:
        return self.background

    def avatar(self, seat: int) -> pygame.Surface | None:
        return self.avatars[seat]

    def spark_frames(self, spark: Spark) -> tuple[pygame.Surface, ...]:
        return self.sparks[spark]


class RecordingSounds[S]:
    """A minigame's sounds (`MatchSounds`) that note what they are given: each match's first state,
    and the states of each frame."""

    def __init__(self) -> None:
        self.started: list[S] = []
        self.heard: list[list[S]] = []

    def start(self, first: S) -> None:
        self.started.append(first)

    def hear(self, states: Sequence[S]) -> None:
        self.heard.append(list(states))  # a copy: the loop reuses its list


class FakeSocket:
    """A UDP socket that never touches the network. It writes down what it is asked, hands out the
    datagrams put in `inbox`, and fails as a card that is down on the cards listed in `down`: it
    will not send through them nor join the group on them."""

    def __init__(self, down: Iterable[str] = ()) -> None:
        self.down: set[str] = set(down)
        self.options: dict[tuple[int, int], int | bytes] = {}  # the last value of each option
        self.joined: list[str] = []  # the cards that joined a group
        self.sent: list[tuple[str, bytes, tuple[str, int]]] = []  # (card, datagram, address)
        self.inbox: deque[tuple[bytes, tuple[str, int]]] = deque()
        self.bound: tuple[str, int] | None = None
        self.blocking: bool = True
        self.closed: bool = False
        self.error: OSError | None = None  # raised by every read while set, as a network gone

    def setsockopt(self, level: int, option: int, value: int | bytes, /) -> None:
        if (level, option) == (socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP) and isinstance(value, bytes):
            card = socket.inet_ntoa(value[4:])  # the group's 4 bytes, then the card's
            if card in self.down:
                raise OSError(f"card {card} is down")
            self.joined.append(card)
        self.options[(level, option)] = value

    def setblocking(self, flag: bool, /) -> None:
        self.blocking = flag

    def bind(self, address: tuple[str, int], /) -> None:
        self.bound = address

    def sendto(self, data: bytes, address: tuple[str, int], /) -> int:
        card = self.options.get((socket.IPPROTO_IP, socket.IP_MULTICAST_IF))
        card_ip = socket.inet_ntoa(card) if isinstance(card, bytes) else ANY_CARD  # none set: the system's
        if card_ip in self.down:
            raise OSError(f"card {card_ip} is down")
        self.sent.append((card_ip, data, address))
        return len(data)

    def recvfrom_into(self, buffer: bytearray, /) -> tuple[int, tuple[str, int]]:
        if self.error is not None:
            raise self.error
        if not self.inbox:
            raise BlockingIOError("nothing to read")
        data, address = self.inbox.popleft()
        buffer[: len(data)] = data
        return len(data), address

    def close(self) -> None:
        self.closed = True


class FakeLink:
    """A connection with no socket and no thread: what one side sends goes, packed and unpacked
    as on the wire, into the other side's queue, and closing one side tells the other, as the end
    of a TCP stream does."""

    def __init__(self, peer_ip: str = SOME_PC_IP, local_ip: str = ANY_ADDRESS) -> None:
        self.peer_ip: str = peer_ip  # the other end's PC
        self.local_ip: str = local_ip  # this end's PC, as the other end dialled it
        self.peer: FakeLink | None = None
        self.inbox: list[Message | LinkEvent] = []
        self.sent: list[Message] = []
        self.closed: bool = False
        self.broken: bool = False  # sending fails, as on a connection that fell

    def send(self, message: Message) -> None:
        if self.broken or self.closed:
            raise OSError("the connection fell")
        self.sent.append(message)
        if self.peer is not None and not self.peer.closed:
            self.peer.inbox.append(unpack_from(pack(message), 0))

    def poll(self) -> list[Message | LinkEvent]:
        items, self.inbox = self.inbox, []
        return items

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            if self.peer is not None:
                self.peer.inbox.append(LinkEvent.CLOSED)


class FakeListener:
    """A host's listener with no socket: a test hands it the connections that arrive, and an
    accept gives the first and closes the listener, as the real one does (ADR 0029)."""

    def __init__(self) -> None:
        self.arrived: list[FakeLink] = []
        self.closed: bool = False

    def accept(self) -> FakeLink | None:
        if self.closed or not self.arrived:
            return None
        self.closed = True
        return self.arrived.pop(0)

    def close(self) -> None:
        self.closed = True


class FakePort:
    """A room's UDP port with no socket: it writes down what it sends, and hands out, once, the
    datagrams a test puts in `inbox`."""

    def __init__(self, port: int, ip: str = ANY_ADDRESS) -> None:
        self.port: int = port
        self.ip: str = ip  # the network card it was bound to; ANY_ADDRESS for every card
        self.peer: tuple[str, int] | None = None  # where it was aimed
        self.sent: list[bytes] = []
        self.inbox: list[bytes] = []
        self.closed: bool = False

    def aim(self, peer: tuple[str, int]) -> None:
        self.peer = peer

    def send(self, datagram: bytes) -> None:
        if self.peer is None:
            raise RuntimeError("no other PC to send to: aim the port first")
        self.sent.append(datagram)

    def receive(self) -> list[bytes]:
        received, self.inbox = self.inbox, []
        return received

    def close(self) -> None:
        self.closed = True


class FakeRoomNetwork:
    """All that one PC's rooms open beyond the announcements, with no socket: its UDP ports, its
    listeners and the connections it starts, each kept in order so a test can look at them. A
    connection it starts is one end of a pair; the other end, in `far_ends`, is the host's, for the
    test to hand to a listener or to speak through itself."""

    def __init__(self, ip: str = SOME_PC_IP) -> None:
        self.ip: str = ip  # this PC's, as the host it connects to sees it
        self.ports: list[FakePort] = []
        self.listeners: list[FakeListener] = []
        self.links: list[FakeLink] = []  # this PC's end of each connection it started
        self.far_ends: list[FakeLink] = []  # the host's end of each
        self.dialled: list[str] = []  # the IP each connection went to
        self.no_ports: bool = False  # the system refuses a UDP socket
        self.port_taken: bool = False  # another game on this PC listens on the lobby's port
        self.refused: bool = False  # nobody listens where this PC connects

    def open_port(self, ip: str) -> FakePort:
        if self.no_ports:
            raise OSError("no socket")
        self.ports.append(FakePort(FIRST_UDP_PORT + len(self.ports), ip))
        return self.ports[-1]

    def listen(self) -> FakeListener:
        if self.port_taken:
            raise OSError("the port is taken")
        self.listeners.append(FakeListener())
        return self.listeners[-1]

    def connect(self, ip: str) -> FakeLink:
        """This PC's end of a new connection to `ip`, with the thread's report already queued."""
        near, far = FakeLink(peer_ip=ip), FakeLink(peer_ip=self.ip, local_ip=ip)
        near.peer, far.peer = far, near
        near.inbox.append(LinkEvent.REFUSED if self.refused else LinkEvent.CONNECTED)
        self.links.append(near)
        self.far_ends.append(far)
        self.dialled.append(ip)
        return near
