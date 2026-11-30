"""Pinta snapshot: what the renderer, the AI and the other PC need from one tick."""

import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.minigame import PLAYERS
from party.core.state import BodyValue, Header, MinigameId, ScoreKind, State

COLUMNS: int = 40  # the floor is a grid of cells, 40 across
ROWS: int = 30  # and 30 down
CELLS: int = COLUMNS * ROWS  # each one byte in the state: who painted it last
NO_PAINT: int = 0  # a bare cell; seat s paints with `paint_of(s)`
MAX_BALLS_PER_SEAT: int = 4  # balls of one seat in the air at once
MAX_BALLS: int = MAX_BALLS_PER_SEAT * PLAYERS  # the state has a slot for each

_PLAYER: str = "4f"  # x, y, aim, charge
_BALL: str = "B3f"  # seat, x, y, z


def paint_of(seat: int) -> int:
    """The byte a cell holds once `seat` has painted it: 1 for seat 0, 2 for seat 1."""
    return seat + 1


class PaintEvent(IntFlag):
    """What happened this tick, one bit each: several splats in one tick make one sound."""

    SHOT = 1  # a ball left a player
    SPLAT = 2  # a ball landed and painted the floor


@dataclass(frozen=True, slots=True)
class PlayerState:
    """A player's centre, where it aims (radians, clockwise on screen from the right) and how far
    its charge has got, from 0 (a tap) to 1 (a full charge)."""

    x: float
    y: float
    aim: float
    charge: float


@dataclass(frozen=True, slots=True)
class BallState:
    """A ball in the air: whose it is, where its shadow is on the floor, and how high it flies."""

    seat: int
    x: float
    y: float
    z: float


EMPTY_BALL: BallState = BallState(0, 0.0, 0.0, 0.0)  # fills the slots of the balls that are not in the air


@dataclass(frozen=True, slots=True)
class PaintState(State[PaintEvent]):
    """The players, the time left, the balls in the air and the floor. The score is each seat's
    share of the floor, in percent (ADR 0037). The floor travels whole, one byte a cell (ADR 0038);
    sending only the cells that changed is issue #32. The balls take a slot each, MAX_BALLS in all,
    so the state has the same size every tick; a count says how many are real."""

    players: tuple[PlayerState, PlayerState]
    ticks_left: int
    balls: tuple[BallState, ...]
    floor: bytes

    MINIGAME = MinigameId.PAINT
    EVENT_BITS = PaintEvent.SHOT | PaintEvent.SPLAT
    # two players, the ticks left, the count of balls, every ball's slot, then the floor
    BODY = struct.Struct(f"!{_PLAYER * PLAYERS}IB{_BALL * MAX_BALLS}{CELLS}s")
    SCORE_KIND = ScoreKind.PERCENT

    def _validate(self) -> None:
        if self.ticks_left < 0:
            raise ValueError(f"ticks_left must not be negative, got {self.ticks_left}")
        if len(self.balls) > MAX_BALLS:
            raise ValueError(f"at most {MAX_BALLS} balls fly at once, got {len(self.balls)}")
        if not all(0 <= ball.seat < PLAYERS for ball in self.balls):
            raise ValueError(f"every ball needs a seat in [0, {PLAYERS - 1}]")
        if len(self.floor) != CELLS:
            raise ValueError(f"the floor has {CELLS} cells, got {len(self.floor)}")
        if max(self.floor) > paint_of(PLAYERS - 1):
            raise ValueError(f"unknown paint {max(self.floor)} on the floor")

    def _body_values(self) -> tuple[BodyValue, ...]:
        values: list[BodyValue] = []
        for player in self.players:
            values += (player.x, player.y, player.aim, player.charge)
        values += (self.ticks_left, len(self.balls))
        for slot in range(MAX_BALLS):
            ball = self.balls[slot] if slot < len(self.balls) else EMPTY_BALL
            values += (ball.seat, ball.x, ball.y, ball.z)
        values.append(self.floor)
        return tuple(values)

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        numbers = [float(value) for value in values[:-1] if not isinstance(value, bytes)]
        floor = values[-1]
        if not isinstance(floor, bytes):
            raise ValueError("the floor must come as bytes")
        players: list[PlayerState] = []
        at = 0
        for _ in range(PLAYERS):
            players.append(PlayerState(*numbers[at:at + 4]))
            at += 4
        ticks_left, count = int(numbers[at]), int(numbers[at + 1])
        at += 2
        balls: list[BallState] = []
        for _ in range(count):
            seat, x, y, z = numbers[at:at + 4]
            balls.append(BallState(int(seat), x, y, z))
            at += 4
        return cls(
            header.tick, PaintEvent(header.events), header.score, header.outcome,
            (players[0], players[1]), ticks_left, tuple(balls), floor,
        )
