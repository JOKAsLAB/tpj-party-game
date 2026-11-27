"""Test doubles shared by more than one test file: stand-ins that take a test, in one tick, to a
moment the real game takes minutes to reach, or that play the network without touching it."""

import socket
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import replace

from party.core.commands import PlayerIntent
from party.core.keyboard import KeyboardController
from party.core.loop import FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState

ANY_CARD: str = "0.0.0.0"  # what a socket sends through before it is told a card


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
