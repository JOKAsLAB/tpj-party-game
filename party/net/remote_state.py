"""The host's states to the guest over UDP, drawn a few ticks late to hide lost datagrams (ADR 0027)."""

import queue
from collections import deque
from collections.abc import Sequence
from typing import Any, Protocol

from party.core.loop import MAX_FRAME_NS, TICK_NS, TICK_RATE
from party.core.state import NO_TICK, State
from party.net.match import MATCH_HEADER, match_header

PLAYOUT_DELAY_TICKS: int = 3  # drawn 3 ticks (50 ms) behind the newest state: 2 lost in a row cost nothing (ADR 0027)
CHECK_SAMPLES: int = 30  # ticks with a state between two checks of the delay: half a second
JUMP_LAG_TICKS: int = PLAYOUT_DELAY_TICKS + MAX_FRAME_NS // TICK_NS  # more than the longest frame's ticks explain
MAX_READ_PER_TICK: int = 2 * JUMP_LAG_TICKS  # more come only after a stop, and the start over keeps the newest
OPENING_TICKS: int = TICK_RATE  # the first second after the first states, where a slow start holds (ADR 0027)


class PlayoutCounts(Protocol):
    """What the guest's debug view reads of its playout, and never writes: how many times the
    picture held, waited and skipped, how many states came late, and, apart, the holds that began
    in the first second after the first states and the ticks the picture stood on them."""

    @property
    def holds(self) -> int: ...

    @property
    def waits(self) -> int: ...

    @property
    def skips(self) -> int: ...

    @property
    def late(self) -> int: ...

    @property
    def opening_holds(self) -> int: ...

    @property
    def opening_held_ticks(self) -> int: ...


class StateCodec[S: State[Any]](Protocol):
    """How a match's states become the payload of a datagram and back (ADR 0048). The host's codec
    encodes each state in tick order; the guest's decodes them as they come, lost or reordered.
    Either may remember what it sent or read, so each side of a match needs a codec of its own."""

    def encode(self, state: S) -> bytes: ...

    def decode(self, payload: bytes) -> S:
        """The state back, or ValueError if the payload is not one."""
        ...


class PackCodec[S: State[Any]]:
    """The whole state in every datagram, as `pack` writes it (P8 p.20): what the hockey and the
    petanque send, small enough whole. It remembers nothing."""

    __slots__ = ("_state_type",)

    def __init__(self, state_type: type[S]) -> None:
        self._state_type: type[S] = state_type

    def encode(self, state: S) -> bytes:
        return state.pack()

    def decode(self, payload: bytes) -> S:
        return self._state_type.unpack(payload)


class StateSender:
    """Host side: each new state in one UDP datagram, after the match number (P8 pp.11 and 20).
    Nothing is resent: the guest draws a few ticks late, so the next state covers a lost one."""

    __slots__ = ("_header", "_codec")

    def __init__(self, match_number: int, codec: StateCodec[Any] | None = None) -> None:
        """`codec` writes each state; with none, the state goes whole, as `pack` writes it."""
        self._header: bytes = match_header(match_number)
        self._codec: StateCodec[Any] | None = codec

    def datagram(self, state: State[Any]) -> bytes:
        """The match number, then the state as the codec writes it (P8 p.20). The join makes a new
        object per tick, against the rule of no new objects per tick: 0.3 µs, so not worth avoiding."""
        codec = self._codec
        return self._header + (state.pack() if codec is None else codec.encode(state))


class RemoteStates[S: State[Any]]:
    """Guest side: the host's states, drawn `PLAYOUT_DELAY_TICKS` behind the newest one, so the
    next state is usually here before it is needed, and two lost in a row cost nothing. The drawn
    moment moves one tick per tick, on this PC's clock; with no newer state, the newest stays on
    screen, never extrapolated. Every `CHECK_SAMPLES` ticks with a state, it checks how far ahead
    of the drawn moment the states came: all further than the delay, it skips the extra; all
    nearer, it waits. When one of the two PCs stood still, it starts over from the newest state,
    and the drawn moment stands still for the rest of that frame. UDP loses, repeats and reorders
    datagrams (P8 p.11); each state carries its tick, so the buffer keeps them in tick order, each
    once. The match reads the room's port once per frame and only queues each datagram; `advance`
    takes them in the tick (Event Queue, P4 pp.34-35). It all runs in the game loop's thread (ADR
    0031), so nothing needs a lock. A new match needs a new object and a new match number. The
    counters are what the guest's debug view shows (`PlayoutCounts`); the holds of the first
    second count apart too, since a slow start holds there until a check mends the delay."""

    __slots__ = (
        "_codec", "_header", "_inbox", "_buffer", "_passed", "_started", "_playout", "_handed",
        "_rate", "_waits_left", "_standing", "_starving", "_samples", "_least", "_most", "_seen",
        "_resume", "_since_start", "_opening_hold", "other_match", "dropped", "late", "holds", "waits", "skips",
        "opening_holds", "opening_held_ticks",
    )

    def __init__(self, state_type: type[S], match_number: int, codec: StateCodec[S] | None = None) -> None:
        """`codec` reads each state; with none, the whole state, as `state_type.unpack` reads it."""
        self._codec: StateCodec[S] = PackCodec(state_type) if codec is None else codec
        self._header: bytes = match_header(match_number)
        self._inbox: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        self._buffer: deque[S] = deque()  # in tick order: the one at or before the drawn moment, then those ahead
        self._passed: list[S] = []  # reused by every advance
        self._started: bool = False  # the first states set the drawn moment
        self._playout: int = 0  # the tick drawn at alpha 0
        self._handed: int = NO_TICK  # advance passed the states up to this tick, or skipped them
        self._rate: int = 1  # ticks the drawn moment moves in this tick: 1, or 0 while it waits or stands still
        self._waits_left: int = 0  # ticks still to wait, to give the delay back
        self._standing: bool = False  # started over in this frame: the drawn moment stands still until the next
        self._starving: bool = False  # no state ahead of the drawn moment
        self._samples: int = 0  # ticks with a state since the last check
        self._least: int = 0  # the least ticks ahead of the drawn moment that a state came, since the last check
        self._most: int = 0  # and the most
        self._seen: int = NO_TICK  # the newest tick of a state that came, kept or late
        self._resume: S | None = None  # in this tick, the newest late state, if it is newer than all kept
        self._since_start: int = 0  # ticks since the first states, up to OPENING_TICKS; a later start over leaves it
        self._opening_hold: bool = False  # the last hold began in the first OPENING_TICKS ticks
        self.other_match: int = 0  # datagrams from another match, normal for a moment around a rematch
        self.dropped: int = 0  # datagrams thrown away because something in them was invalid
        self.late: int = 0  # states that came after their tick was drawn, or twice
        self.holds: int = 0  # times the picture stopped on the newest state, with no newer one
        self.waits: int = 0  # times the drawn moment waited, because the states came later than before
        self.skips: int = 0  # times it skipped: the states came earlier, or one of the PCs stood still
        self.opening_holds: int = 0  # holds that began in the first OPENING_TICKS ticks after the first states
        self.opening_held_ticks: int = 0  # ticks the picture stood on those holds, each to its end

    def receive(self, datagram: bytes) -> None:
        """Queue one datagram, read from the room's port; the next advance takes it."""
        self._inbox.put(datagram)

    def begin_frame(self) -> None:
        """Once per frame, before its ticks, even with none. After a slow frame, the fixed step runs
        the ticks it owes in a row, at once (the accumulator, not in the slides: Nystrom, "Game
        Loop", and Fiedler, "Fix Your Timestep!"), so those after a start over bring no time: the
        drawn moment stands still in them, and moves on from the next frame, a newer state or not."""
        if self._standing:
            self._standing = False
            self._rate = 1

    def advance(self) -> Sequence[S]:
        """Once per tick, in the frame `begin_frame` began: move the drawn moment on, take the
        datagrams queued before this call, and mend the delay when the states say so. Returns the
        states the drawn moment passed, oldest first, each once, for their events. When it starts
        over, it passes none of those it skips, as they are too old to play. After this PC stood
        still, it reads only the newest MAX_READ_PER_TICK datagrams. The list is reused on the next
        advance: copy it to keep it."""
        passed = self._passed
        passed.clear()
        if self._started:
            self._playout += self._rate
            if self._since_start < OPENING_TICKS:
                self._since_start += 1
        overdue = self._playout - self._seen - 1  # ticks since the state after the newest that came was due
        queued = self._inbox.qsize()  # only this thread takes, so they are all still there
        for _ in range(queued - MAX_READ_PER_TICK):  # after a stop: the start over would skip them anyway
            self._inbox.get_nowait()
        nearest: int | None = None  # the least ticks ahead among the states that came this tick
        for _ in range(min(queued, MAX_READ_PER_TICK)):
            ahead = self._take(self._inbox.get_nowait())
            if ahead is not None and (nearest is None or ahead < nearest):
                nearest = ahead
        buffer = self._buffer
        resume = self._resume
        self._resume = None
        # the host stood still: a late state newer than all came, nothing newer did, and before this tick nothing had
        # come for longer than a slow frame explains. An old straggler does not count, nor late states that keep coming
        host_stood_still = False
        if resume is not None:
            if resume.tick > buffer[-1].tick and overdue > JUMP_LAG_TICKS:
                buffer.append(resume)
                host_stood_still = True
            else:
                self.late += 1  # it does not start over from it, so it was only late
        if not buffer:
            return passed
        newest = buffer[-1].tick
        this_pc_stood_still = newest - self._playout > JUMP_LAG_TICKS  # what came meanwhile is too old to play
        if not self._started or host_stood_still or this_pc_stood_still:
            self._start_over(newest)
        if self._standing:  # it started over in this frame: its other ticks bring no time
            return passed
        if nearest is not None:
            self._check(nearest)
        if self._waits_left:
            self._waits_left -= 1
            self._rate = 0
        else:
            self._rate = 1
        starving = newest <= self._playout
        if starving and not self._starving:
            self.holds += 1
            self._opening_hold = self._since_start < OPENING_TICKS
            if self._opening_hold:
                self.opening_holds += 1
        if starving and self._opening_hold:
            self.opening_held_ticks += 1
        self._starving = starving
        for state in buffer:
            if state.tick > self._playout:
                break
            if state.tick > self._handed:
                passed.append(state)
        if passed:
            self._handed = passed[-1].tick
        self._prune()
        return passed

    def frame(self, alpha: float) -> tuple[S, S, float] | None:
        """Double Buffer (P4 p.23): two finished states and where to draw between them, as the
        renderer takes them, for `alpha`, the fraction of a tick the loop has left. The same state
        twice, at 0, until the drawn moment reaches the first state, and while no newer one has
        come; while it waits, or stands still in the frame of a start over, `alpha` does not move it. None
        before any state. Each call makes a tuple, against the rule of no new objects per frame:
        0.1 µs, so not worth avoiding."""
        buffer = self._buffer
        if not buffer:
            return None
        first = buffer[0]
        if len(buffer) == 1 or first.tick > self._playout:
            return first, first, 0.0
        second = buffer[1]
        drawn = self._playout + alpha * self._rate
        return first, second, (drawn - first.tick) / (second.tick - first.tick)

    def _check(self, ahead: int) -> None:
        """Every CHECK_SAMPLES ticks with a state, compare how far ahead of the drawn moment the
        states came with the delay. All further: the network got faster, or this PC's clock slower,
        so skip the extra, least - delay ticks. All nearer: the network got slower, or this clock
        faster, so wait the missing ticks, delay - most. A lost state adds no sample, and a burst of
        ticks in one frame adds its oldest state's, so neither moves the delay."""
        if self._samples == 0:
            self._least = self._most = ahead
        else:
            self._least = min(self._least, ahead)
            self._most = max(self._most, ahead)
        self._samples += 1
        if self._samples < CHECK_SAMPLES:
            return
        self._samples = 0
        if self._least > PLAYOUT_DELAY_TICKS:
            self._playout += self._least - PLAYOUT_DELAY_TICKS
            self.skips += 1
        elif self._most < PLAYOUT_DELAY_TICKS:
            self._waits_left = PLAYOUT_DELAY_TICKS - self._most
            self.waits += 1

    def _start_over(self, newest: int) -> None:
        """At the first states, and when one of the PCs stood still: draw the delay behind the
        newest state, as if it had just come on time, and stand still for the rest of this frame. A
        slow frame runs its ticks in a row, and the first takes all the states, so moving on in the
        others would run the drawn moment past them; the next frame says time moved on. The states
        at or before that moment are not passed, and a state already passed is not passed again,
        even if the drawn moment goes back."""
        if self._started:
            self.skips += 1
        self._started = True
        self._playout = newest - PLAYOUT_DELAY_TICKS
        self._handed = max(self._handed, self._playout)
        self._rate, self._waits_left = 0, 0  # it stands still, and a wait under way is void
        self._standing = True
        self._samples = 0  # the check starts over too: the samples so far were taken from the old drawn moment
        self._prune()

    def _prune(self) -> None:
        """Drop the states behind the drawn moment, but the last one: the interpolation starts there."""
        buffer = self._buffer
        while len(buffer) > 1 and buffer[1].tick <= self._playout:
            buffer.popleft()

    def _take(self, datagram: bytes) -> int | None:
        """Skip a datagram from another match or one that does not unpack; keep the state in tick
        order, unless its tick is already drawn or already kept. The newest late state, if newer
        than all, is kept aside: if nothing newer comes in this tick, and before it the state after
        the newest that came was overdue by more than JUMP_LAG_TICKS, the host stood still, and
        `advance` starts over from it, the newest of the ticks the host ran in a row when it came
        back. Returns how many ticks ahead of the drawn moment the state came, late ones too, for
        `_check`; None for a skipped datagram and before the first states. The slice and the
        unpack make objects for every datagram, against the rule of no new objects per tick: the
        guest side costs under 4 µs per tick in all (docs/defesa/p08_rede.md)."""
        if len(datagram) < MATCH_HEADER.size:  # not even a match number
            self.dropped += 1
            return None
        if not datagram.startswith(self._header):
            self.other_match += 1
            return None
        try:
            state = self._codec.decode(datagram[MATCH_HEADER.size:])
        except ValueError:
            self.dropped += 1
            return None
        if state.tick > self._seen:
            self._seen = state.tick
        buffer = self._buffer
        ahead = state.tick - self._playout
        # drawn already, or, at the start, older than the one on screen
        if self._started and (ahead <= 0 or state.tick < buffer[0].tick):
            newest = buffer[-1] if self._resume is None else self._resume
            if state.tick > newest.tick:  # it may be where advance starts over: not counted as late yet
                if self._resume is not None:
                    self.late += 1  # the one it replaces is only late
                self._resume = state
            else:
                self.late += 1
        elif not buffer or state.tick > buffer[-1].tick:  # the usual case: the newest so far
            buffer.append(state)
        else:
            for index, kept in enumerate(buffer):
                if kept.tick == state.tick:  # a repeat
                    self.late += 1
                    break
                if kept.tick > state.tick:  # out of order: into its place
                    buffer.insert(index, state)
                    break
        return ahead if self._started else None
