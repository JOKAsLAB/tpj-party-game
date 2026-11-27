"""The guest's commands to the host over UDP, repeated in every datagram (ADR 0026)."""

import queue
import struct
from collections import deque
from collections.abc import Sequence
from typing import Any

from party.core.commands import Aim, Command, Move, Neutral, unpack_command
from party.core.loop import TICK_RATE
from party.core.state import State

RESEND_TICKS: int = TICK_RATE  # each datagram repeats the last second of one-off commands (ADR 0026)
NO_TICK: int = -1  # before the first tick; every real tick is 0 or more
MATCH_HEADER: struct.Struct = struct.Struct("!B")  # the match number, first in every datagram
MATCH_NUMBERS: int = 256**MATCH_HEADER.size  # all that the header holds: 0 to 255 in one byte


def _match_header(match_number: int) -> bytes:
    """The match number in bytes, to start every datagram of that match. After a rematch, ticks
    start again from 0, so the tick alone cannot tell a late datagram from the match before. The
    lobby must give each match a number different from the one before, in a new room too."""
    if not 0 <= match_number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {match_number}")
    return MATCH_HEADER.pack(match_number)


class CommandSender:
    """Guest side: one UDP datagram per tick, so a lost one costs a tick, because the next one
    repeats what it had (P8 pp.11 and 20). It carries the Charge, Release and Neutral of the last
    second, in order, and the current Move and Aim. Those two go as the latest value only: the host
    runs a whole datagram in one tick, so an older value would be overwritten at once. Ticks must
    go up from one datagram to the next, or the host would take the second one as a repeat. Every
    datagram starts with the match number, agreed with the host in the lobby; a new match needs a
    new sender and a new number, because its ticks start again."""

    __slots__ = ("_header", "_recent", "_move", "_aim", "_parts", "_last_tick")

    def __init__(self, match_number: int) -> None:
        self._header: bytes = _match_header(match_number)
        self._recent: deque[tuple[int, bytes]] = deque()  # (tick, packed) of the one-off commands
        self._move: bytes = b""  # the current Move, packed; empty until the first one
        self._aim: bytes = b""  # the current Aim, packed; empty until the first one
        self._parts: list[bytes] = []  # reused by every datagram
        self._last_tick: int = NO_TICK

    def datagram(self, tick: int, commands: Sequence[Command]) -> bytes:
        """The datagram for `tick`: the match number, then the commands, with this tick's local ones
        in. Empty while there is nothing to say, so the caller can skip sending it."""
        if tick <= self._last_tick:
            raise ValueError(f"tick {tick} must come after {self._last_tick}")
        for command in commands:
            if command.tick != tick:
                raise ValueError(f"a command for tick {command.tick} in the datagram for tick {tick}")
        self._last_tick = tick
        for command in commands:
            self._keep(command)
        oldest = tick - RESEND_TICKS
        while self._recent and self._recent[0][0] <= oldest:
            self._recent.popleft()
        if not (self._recent or self._move or self._aim):
            return b""
        parts = self._parts
        parts.clear()
        parts.append(self._header)
        for _, packed in self._recent:
            parts.append(packed)
        parts.append(self._move)
        parts.append(self._aim)
        return b"".join(parts)

    def _keep(self, command: Command) -> None:
        """Pack each command once, when it is made: every datagram after that only joins bytes."""
        if isinstance(command, Move):
            self._move = command.pack()
        elif isinstance(command, Aim):
            self._aim = command.pack()
        else:
            self._recent.append((command.tick, command.pack()))
            if isinstance(command, Neutral):  # it also stops the paddle and the aim
                if self._move:
                    self._move = Move(command.tick, 0.0, 0.0).pack()
                if self._aim:
                    self._aim = Aim(command.tick, 0.0).pack()


class NetworkController:
    """Host side: the other PC's player as one more controller (Command, P4 pp.3-7), so the
    minigame gets its commands the same way as the keyboard's and the AI's. The network thread
    only queues each datagram and returns; `poll` takes them later, in the game loop's thread and
    in arrival order (Event Queue, P4 pp.34-35), so the filter needs no lock. UDP does not resend
    what it loses (P8 p.11), and a datagram can also come twice or out of order; every datagram
    repeats the last second, and each command carries its tick, so the host takes only those newer
    than the newest it has taken: each once, in the order they were made. A new match needs a new
    controller and a new match number: its ticks start again, and a late datagram from the match
    before, with higher ticks, would hold back every command of the new one."""

    __slots__ = ("_header", "_inbox", "_commands", "_unpacked", "_newest_tick", "other_match", "dropped")

    def __init__(self, match_number: int) -> None:
        self._header: bytes = _match_header(match_number)  # every datagram of this match starts with it
        self._inbox: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        self._commands: list[Command] = []  # reused by every poll
        self._unpacked: list[Command] = []  # one datagram's commands before the filter; reused
        self._newest_tick: int = NO_TICK  # every guest command up to this tick is taken or lost
        self.other_match: int = 0  # datagrams from another match, normal for a moment around a rematch
        self.dropped: int = 0  # datagrams thrown away whole because something in them was invalid

    def receive(self, datagram: bytes) -> None:
        """Queue one datagram; safe to call from the network thread."""
        self._inbox.put(datagram)

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        """The guest's new commands, oldest first, from the datagrams queued before this poll
        began; any that come meanwhile wait for the next one, so a flood cannot hold the loop. The
        host runs them in the tick they arrive, so `tick` and `state` are not used. The list is
        reused on the next poll: copy it to keep it."""
        self._commands.clear()
        for _ in range(self._inbox.qsize()):  # only this thread takes, so they are all still there
            self._take(self._inbox.get_nowait())
        return self._commands

    def _take(self, datagram: bytes) -> None:
        """Skip a datagram from another match, then unpack the whole datagram before taking
        anything: one invalid command drops it all. This makes an object for every command, repeats
        included, against the rule of no new objects per tick: measured at about 1 µs per tick
        (docs/defesa/p08_rede.md), so not worth it."""
        if len(datagram) < MATCH_HEADER.size:  # not even a match number
            self.dropped += 1
            return
        if not datagram.startswith(self._header):
            self.other_match += 1
            return
        unpacked = self._unpacked
        unpacked.clear()
        offset = MATCH_HEADER.size
        try:
            while offset < len(datagram):
                command, offset = unpack_command(datagram, offset)
                unpacked.append(command)
        except ValueError:
            self.dropped += 1
            return
        floor = self._newest_tick  # fixed for the whole datagram: one tick can hold several commands
        for command in unpacked:
            if command.tick > floor:
                self._commands.append(command)
                self._newest_tick = max(self._newest_tick, command.tick)
