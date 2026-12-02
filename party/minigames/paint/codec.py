"""The Pinta's states over the network: the cells that changed, and now and then the whole floor."""

import struct
from array import array
from collections import deque

from party.core.minigame import PLAYERS
from party.minigames.paint.state import CELLS, PaintState, paint_of
from party.net.match import MATCH_HEADER

MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
MAX_PAYLOAD: int = MAX_UDP_PAYLOAD - MATCH_HEADER.size  # what a state may take after the match number
REPEAT_TICKS: int = 8  # a cell that changed goes in this many datagrams in a row: 7 lost in a row cost nothing
KEYFRAME_TICKS: int = 60  # the whole floor once a second, which mends whatever a longer loss left wrong
KEYFRAME: int = 0  # the first byte of a payload: the whole floor follows the rest of the state
CHANGES: int = 1  # or only the cells that changed in the last REPEAT_TICKS ticks
NO_TICK: int = -1  # a cell the guest has heard nothing about yet

_KIND: struct.Struct = struct.Struct("!B")
_COUNT: struct.Struct = struct.Struct("!H")  # how many changed cells follow
_CHANGE: struct.Struct = struct.Struct("!HB")  # a cell's index and its paint, as it is on the payload's tick
_TICK: struct.Struct = struct.Struct("!xI")  # the state's header: the minigame's byte, then the tick (core/state.py)
HEAD_SIZE: int = PaintState.packed_size() - CELLS  # the state as `pack` writes it, but the floor, which comes last
MAX_CHANGES: int = (MAX_PAYLOAD - _KIND.size - HEAD_SIZE - _COUNT.size) // _CHANGE.size
TOP_PAINT: int = paint_of(PLAYERS - 1)  # no cell holds a higher byte


class PaintCodec:
    """The Pinta's states as datagram payloads (StateCodec, ADR 0048): only the cells that changed
    travel, the differences of P8 p.20, and every datagram stays under the MTU (P8 p.7). A payload
    is the state as `pack` writes it without the floor, then either the whole floor (a keyframe,
    every KEYFRAME_TICKS and the first) or the cells that changed in the last REPEAT_TICKS ticks,
    each with its paint on the payload's tick: a value, not a difference, so a cell that travels
    twice does no harm. UDP loses and reorders datagrams (P8 p.11): a lost one is mended by the
    next ones, which repeat its cells, and a longer loss by the next keyframe. The guest keeps the
    tick of the value each cell shows, so a late datagram never takes newer paint back. The host
    uses `encode` and the guest `decode`; each side needs a codec of its own."""

    __slots__ = ("_sent_floor", "_recent", "_last_keyframe", "_floor", "_cell_ticks")

    def __init__(self) -> None:
        self._sent_floor: bytes | None = None  # host: the floor of the last state encoded
        self._recent: deque[tuple[int, int]] = deque()  # host: (tick, cell) of the changes not yet REPEAT_TICKS old
        self._last_keyframe: int | None = None  # host: the tick of the last whole floor sent
        self._floor: bytearray = bytearray(CELLS)  # guest: the floor as the datagrams read so far say
        self._cell_ticks: array[int] = array("l", [NO_TICK]) * CELLS  # guest: the tick of each cell's value

    def encode(self, state: PaintState) -> bytes:
        """The payload of `state`, the next of the match in tick order. A floor shared with the state
        before (the simulation copies it only when it changes) needs no comparing."""
        tick, floor = state.tick, state.floor
        recent = self._recent
        before = self._sent_floor
        if before is not None and floor is not before and floor != before:
            recent.extend((tick, cell) for cell, (old, new) in enumerate(zip(before, floor)) if old != new)
        self._sent_floor = floor
        while recent and recent[0][0] <= tick - REPEAT_TICKS:
            recent.popleft()
        cells = dict.fromkeys(cell for _, cell in recent)  # each cell once, in the order it changed
        head = state.pack()[:HEAD_SIZE]
        if self._last_keyframe is None or tick - self._last_keyframe >= KEYFRAME_TICKS or len(cells) > MAX_CHANGES:
            self._last_keyframe = tick
            return _KIND.pack(KEYFRAME) + head + floor
        changes = b"".join(_CHANGE.pack(cell, floor[cell]) for cell in cells)
        return _KIND.pack(CHANGES) + head + _COUNT.pack(len(cells)) + changes

    def decode(self, payload: bytes) -> PaintState:
        """The state a payload carries, with the floor as every payload read so far says. A cell
        takes a value only from a payload of a later tick than the value it has. A payload that is
        not one raises ValueError, before it changes anything."""
        if len(payload) < _KIND.size + HEAD_SIZE:
            raise ValueError(f"a Pinta payload takes {_KIND.size + HEAD_SIZE} bytes at least, got {len(payload)}")
        kind = payload[0]
        head = payload[_KIND.size:_KIND.size + HEAD_SIZE]
        rest = payload[_KIND.size + HEAD_SIZE:]
        (tick,) = _TICK.unpack_from(head)
        if kind == KEYFRAME:
            self._apply_floor(tick, rest)
        elif kind == CHANGES:
            self._apply_changes(tick, rest)
        else:
            raise ValueError(f"unknown kind of Pinta payload {kind}")
        return PaintState.unpack(head + bytes(self._floor))

    def _apply_floor(self, tick: int, floor: bytes) -> None:
        if len(floor) != CELLS or max(floor) > TOP_PAINT:
            raise ValueError("a keyframe needs a whole floor of known paint")
        mine, ticks = self._floor, self._cell_ticks
        for cell in range(CELLS):
            if ticks[cell] < tick:
                mine[cell] = floor[cell]
                ticks[cell] = tick

    def _apply_changes(self, tick: int, rest: bytes) -> None:
        if len(rest) < _COUNT.size:
            raise ValueError("the changed cells need their count")
        (count,) = _COUNT.unpack_from(rest)
        if len(rest) != _COUNT.size + count * _CHANGE.size:
            raise ValueError(f"{count} changed cells take {count * _CHANGE.size} bytes, got {len(rest) - _COUNT.size}")
        changes = [_CHANGE.unpack_from(rest, _COUNT.size + i * _CHANGE.size) for i in range(count)]
        if any(cell >= CELLS or paint > TOP_PAINT for cell, paint in changes):
            raise ValueError("a changed cell off the floor, or of unknown paint")
        mine, ticks = self._floor, self._cell_ticks
        for cell, paint in changes:
            if ticks[cell] < tick:
                mine[cell] = paint
                ticks[cell] = tick
