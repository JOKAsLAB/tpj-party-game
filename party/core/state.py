"""Snapshot format shared by the minigames: what the renderer, the AI and the network read."""

import math
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, IntEnum, IntFlag
from typing import ClassVar, Self

MAX_TICK: int = 2**32 - 1  # the tick travels as an unsigned 32-bit integer
NO_TICK: int = -1  # "none yet": before the first tick, since every real tick is 0 or more
SCORE_MAX: int = 255  # each player's score travels as one unsigned byte
PERCENT_MAX: int = 100  # a score that is a share of something goes up to all of it

BodyValue = float | int | bytes  # one field of a state's body: a number, or bytes of a fixed length (`Ns`)

# minigame id, tick, event bits, the two scores and the outcome; network byte order
_HEADER: struct.Struct = struct.Struct("!BIHBBB")


def check_tick(tick: int) -> None:
    """Ticks count from 0 and must fit the 4 bytes they travel in."""
    if not 0 <= tick <= MAX_TICK:
        raise ValueError(f"tick must be in [0, {MAX_TICK}], got {tick}")


class MinigameId(IntEnum):
    HOCKEY = 1
    PAINT = 2
    PETANQUE = 3


class Outcome(IntEnum):
    """Whether the match is still being played, which seat won it, or that it ended level. It
    travels in the header, so the other PC learns that the match is over from the state alone."""

    PLAYING = 0
    SEAT_0_WON = 1
    SEAT_1_WON = 2
    DRAW = 3  # a match that ends on time with the scores level (ADR 0037)


class ScoreKind(Enum):
    """What a minigame's score counts. It never travels: each side knows it from the state's class."""

    POINTS = 1  # points scored one at a time, never taken back: the hockey's goals
    PERCENT = 2  # a share that goes up and down, from 0 to PERCENT_MAX: the Pinta's area painted


WON_BY: tuple[Outcome, Outcome] = (Outcome.SEAT_0_WON, Outcome.SEAT_1_WON)  # each seat's win


@dataclass(frozen=True, slots=True)
class Header:
    """What every state starts with, as `unpack` reads it before the minigame's own fields."""

    tick: int
    events: int
    score: tuple[int, int]
    outcome: Outcome


@dataclass(frozen=True, slots=True)
class State[E: IntFlag](ABC):
    """One finished tick, never changed after it is made (the idea of Double Buffer, P4):
    the renderer, the AI and the network never see a world halfway through an update.
    `E` is the minigame's event flags, so `GOAL in state.events` is checked by the type checker.
    `score` and `outcome` are the same in every minigame; `SCORE_KIND` says what the score
    counts, so the events and the HUD know whether a score that goes up is a goal. The fields come
    in the order they travel: the header's first, then the minigame's own."""

    tick: int
    events: E
    score: tuple[int, int]
    outcome: Outcome

    MINIGAME: ClassVar[MinigameId]
    EVENT_BITS: ClassVar[int]
    BODY: ClassVar[struct.Struct]
    SCORE_KIND: ClassVar[ScoreKind] = ScoreKind.POINTS

    def __post_init__(self) -> None:
        check_tick(self.tick)
        # int() first: ~ on an IntFlag only flips the bits the flag defines, so it would give 0.
        unknown = int(self.events) & ~int(self.EVENT_BITS)
        if unknown:
            raise ValueError(f"unknown event bits {unknown:#x}")
        top = PERCENT_MAX if self.SCORE_KIND is ScoreKind.PERCENT else SCORE_MAX
        if not all(0 <= points <= top for points in self.score):
            raise ValueError(f"scores must be in [0, {top}], got {self.score}")
        if not all(math.isfinite(value) for value in self._body_values() if isinstance(value, float)):
            raise ValueError(f"{type(self).__name__} holds a NaN or an infinite number")
        self._validate()

    def _validate(self) -> None:
        """Checks of one minigame; the tick, the events, the score and the numbers are already checked."""

    @abstractmethod
    def _body_values(self) -> tuple[BodyValue, ...]:
        """The fields after the header, in `BODY` order."""

    @classmethod
    @abstractmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        """Rebuild the state from its header and the unpacked `BODY`."""

    @classmethod
    def packed_size(cls) -> int:
        return _HEADER.size + cls.BODY.size

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20), the same size every tick."""
        header = _HEADER.pack(self.MINIGAME, self.tick, self.events, *self.score, self.outcome)
        return header + self.BODY.pack(*self._body_values())

    @classmethod
    def unpack(cls, data: bytes) -> Self:
        """The state back from the bytes of `pack`. A wrong size, another minigame's id or an
        unknown outcome raises ValueError."""
        if len(data) != cls.packed_size():
            raise ValueError(f"{cls.__name__} takes {cls.packed_size()} bytes, got {len(data)}")
        minigame, tick, events, first_score, second_score, outcome = _HEADER.unpack_from(data)
        if minigame != cls.MINIGAME:
            raise ValueError(f"expected minigame {cls.MINIGAME}, got {minigame}")
        header = Header(tick, events, (first_score, second_score), Outcome(outcome))
        return cls._from_body(header, cls.BODY.unpack_from(data, _HEADER.size))
