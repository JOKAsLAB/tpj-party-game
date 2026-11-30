"""Hockey snapshot: what the renderer, the AI and the other PC need from one tick."""

import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.state import BodyValue, Header, MinigameId, State

NO_POWERUP: int = 0  # the kind of an empty ice; kind k > 0 is the k-th power-up type in powerups.json
POWERUP_KIND_MAX: int = 255  # the kind travels as one unsigned byte


class HockeyEvent(IntFlag):
    """What happened this tick, one bit each: several hits in one tick make one sound."""

    GOAL = 1
    PUCK_HIT_PADDLE = 2
    PUCK_HIT_WALL = 4
    POWERUP_TAKEN = 8
    SERVE = 16  # the puck and the paddles were put back for a serve, in one jump


@dataclass(frozen=True, slots=True)
class PuckState:
    x: float
    y: float
    vx: float
    vy: float


@dataclass(frozen=True, slots=True)
class PaddleState:
    """Only the centre: a round paddle looks the same at every angle (ADR 0020)."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class PowerUpState:
    """The power-up on the ice, if any. It names its type by number, which fits one byte."""

    kind: int
    x: float
    y: float


NO_POWERUP_STATE: PowerUpState = PowerUpState(NO_POWERUP, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class HockeyState(State[HockeyEvent]):
    puck: PuckState
    paddles: tuple[PaddleState, PaddleState]
    powerup: PowerUpState = NO_POWERUP_STATE

    MINIGAME = MinigameId.HOCKEY
    EVENT_BITS = (
        HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN
        | HockeyEvent.SERVE
    )
    BODY = struct.Struct("!4f4fB2f")  # puck x y vx vy, two paddles x y, power-up kind x y

    def _validate(self) -> None:
        if not NO_POWERUP <= self.powerup.kind <= POWERUP_KIND_MAX:
            raise ValueError(
                f"power-up kind must be in [{NO_POWERUP}, {POWERUP_KIND_MAX}], got {self.powerup.kind}"
            )

    def _body_values(self) -> tuple[BodyValue, ...]:
        puck = self.puck
        left, right = self.paddles
        return (
            puck.x, puck.y, puck.vx, puck.vy,
            left.x, left.y,
            right.x, right.y,
            self.powerup.kind, self.powerup.x, self.powerup.y,
        )

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        px, py, pvx, pvy, lx, ly, rx, ry, kind, ux, uy = values
        return cls(
            header.tick,
            HockeyEvent(header.events),
            header.score,
            header.outcome,
            PuckState(px, py, pvx, pvy),
            (PaddleState(lx, ly), PaddleState(rx, ry)),
            PowerUpState(int(kind), ux, uy),
        )
