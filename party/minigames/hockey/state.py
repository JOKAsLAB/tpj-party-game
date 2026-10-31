"""Hockey snapshot: what the renderer, the AI and the other PC need from one tick."""

import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.state import MinigameId, State

SCORE_MAX: int = 255  # a score travels as one unsigned byte


class HockeyEvent(IntFlag):
    """What happened this tick, one bit each: several hits in one tick make one sound."""

    GOAL = 1
    PUCK_HIT_PADDLE = 2
    PUCK_HIT_WALL = 4


@dataclass(frozen=True, slots=True)
class PuckState:
    x: float
    y: float
    vx: float
    vy: float


@dataclass(frozen=True, slots=True)
class PaddleState:
    x: float
    y: float
    angle: float


@dataclass(frozen=True, slots=True)
class HockeyState(State[HockeyEvent]):
    puck: PuckState
    paddles: tuple[PaddleState, PaddleState]
    score: tuple[int, int]

    MINIGAME = MinigameId.HOCKEY
    EVENT_BITS = HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL
    BODY = struct.Struct("!4f6f2B")  # puck x y vx vy, two paddles x y angle, two scores

    def _validate(self) -> None:
        if not all(0 <= points <= SCORE_MAX for points in self.score):
            raise ValueError(f"scores must be in [0, {SCORE_MAX}], got {self.score}")

    def _body_values(self) -> tuple[float | int, ...]:
        puck = self.puck
        left, right = self.paddles
        return (
            puck.x, puck.y, puck.vx, puck.vy,
            left.x, left.y, left.angle,
            right.x, right.y, right.angle,
            *self.score,
        )

    @classmethod
    def _from_body(cls, tick: int, events: int, values: tuple[float | int, ...]) -> Self:
        px, py, pvx, pvy, lx, ly, la, rx, ry, ra, left_score, right_score = values
        return cls(
            tick,
            HockeyEvent(events),
            PuckState(px, py, pvx, pvy),
            (PaddleState(lx, ly, la), PaddleState(rx, ry, ra)),
            (int(left_score), int(right_score)),
        )
