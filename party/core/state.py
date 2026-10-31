"""Snapshot format shared by the minigames: what the renderer, the AI and the network read."""

import math
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import ClassVar, Self

MAX_TICK: int = 2**32 - 1  # the tick travels as an unsigned 32-bit integer

_HEADER: struct.Struct = struct.Struct("!BIH")  # minigame id, tick, event bits; network byte order


def check_tick(tick: int) -> None:
    """Ticks count from 0 and must fit the 4 bytes they travel in."""
    if not 0 <= tick <= MAX_TICK:
        raise ValueError(f"tick must be in [0, {MAX_TICK}], got {tick}")


class MinigameId(IntEnum):
    HOCKEY = 1


@dataclass(frozen=True, slots=True)
class State[E: IntFlag](ABC):
    """One finished tick, never changed after it is made (the idea of Double Buffer, P4):
    the renderer, the AI and the network never see a world halfway through an update.
    `E` is the minigame's event flags, so `GOAL in state.events` is checked by the type checker."""

    tick: int
    events: E

    MINIGAME: ClassVar[MinigameId]
    EVENT_BITS: ClassVar[int]
    BODY: ClassVar[struct.Struct]

    def __post_init__(self) -> None:
        check_tick(self.tick)
        # int() first: ~ on an IntFlag only flips the bits the flag defines, so it would give 0.
        unknown = int(self.events) & ~int(self.EVENT_BITS)
        if unknown:
            raise ValueError(f"unknown event bits {unknown:#x}")
        if not all(math.isfinite(value) for value in self._body_values()):
            raise ValueError(f"{type(self).__name__} holds a NaN or an infinite number")
        self._validate()

    def _validate(self) -> None:
        """Checks of one minigame; the tick, the events and the numbers are already checked."""

    @abstractmethod
    def _body_values(self) -> tuple[float | int, ...]:
        """The fields after the header, in `BODY` order."""

    @classmethod
    @abstractmethod
    def _from_body(cls, tick: int, events: int, values: tuple[float | int, ...]) -> Self:
        """Rebuild the state from the header fields and the unpacked `BODY`."""

    @classmethod
    def packed_size(cls) -> int:
        return _HEADER.size + cls.BODY.size

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20), the same size every tick."""
        return _HEADER.pack(self.MINIGAME, self.tick, self.events) + self.BODY.pack(*self._body_values())

    @classmethod
    def unpack(cls, data: bytes) -> Self:
        if len(data) != cls.packed_size():
            raise ValueError(f"{cls.__name__} takes {cls.packed_size()} bytes, got {len(data)}")
        minigame, tick, events = _HEADER.unpack_from(data)
        if minigame != cls.MINIGAME:
            raise ValueError(f"expected minigame {cls.MINIGAME}, got {minigame}")
        return cls._from_body(tick, events, cls.BODY.unpack_from(data, _HEADER.size))
