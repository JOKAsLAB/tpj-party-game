"""Petanque snapshot: what the renderer, the AI and the other PC need from one tick."""

import struct
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import Self

from party.core.minigame import PLAYERS
from party.core.state import BodyValue, Header, MinigameId, State

BALLS_PER_SEAT: int = 3  # design.md: each player has three balls a round
MAX_BALLS: int = BALLS_PER_SEAT * PLAYERS  # the state has a slot for each
CHARGE_MIN: float = 0.0  # a tap
CHARGE_MAX: float = 1.0  # a full charge

_TURN: str = "2B2f2B"  # phase, thrower, the thrower's aim and charge, each seat's balls left
_JACK: str = "2f?"  # x, y, still on the field
_BALL: str = "B3f"  # seat, x, y, z
_FIXED_VALUES: int = 10  # the values before the ball slots: six of _TURN, three of _JACK and the ball count
_BALL_VALUES: int = 4  # the values of a ball slot, as _BALL packs them


class Phase(IntEnum):
    """Where the round is. A small state machine, a DFA (P5 p.8): the phase says what a tick does
    with the thrower's intent, and only the simulation moves it on."""

    AIMING = 0  # the thrower turns the aim and charges; the other seat waits
    MOVING = 1  # a ball flies or something still rolls; nobody plays
    ROUND_OVER = 2  # every ball has stopped and the round's points are given; a pause, then the next round


class PetanqueEvent(IntFlag):
    """What happened this tick, one bit each: several hits of one kind in one tick make one sound."""

    THROW = 1  # a ball left the throwing circle
    LAND = 2  # a ball touched the ground and started to roll
    OUT = 4  # a ball or the jack left the field and is out of the round
    UNDO = 8  # the field went back to before a throw (#38)
    BALL_HIT = 16  # two balls hit each other
    JACK_HIT = 32  # a ball and the jack hit each other
    STONE_HIT = 64  # a ball or the jack hit a stone


@dataclass(frozen=True, slots=True)
class JackState:
    """The jack, the small ball everyone aims at, and whether it is still on the field. A jack
    knocked off the field makes the round void (ADR 0045)."""

    x: float
    y: float
    in_play: bool = True


@dataclass(frozen=True, slots=True)
class BallState:
    """A ball in play: whose it is, where its shadow is on the ground, and how high it flies (0
    once it has landed)."""

    seat: int
    x: float
    y: float
    z: float = 0.0


EMPTY_BALL: BallState = BallState(0, 0.0, 0.0)  # fills the slots of the balls not in play


@dataclass(frozen=True, slots=True)
class PetanqueState(State[PetanqueEvent]):
    """The turn, the jack and the balls in play, in the order they were thrown. The score counts
    points, as the hockey's goals do. `aim` and `charge` are the thrower's: the other seat has
    nothing to show while it waits. A ball knocked off the field leaves `balls` but still counts
    as thrown, so `balls_left` says what each seat may still throw. The balls take a slot each,
    MAX_BALLS in all, so the state has the same size every tick; a count says how many are real."""

    phase: Phase
    thrower: int
    aim: float
    charge: float
    balls_left: tuple[int, int]
    jack: JackState
    balls: tuple[BallState, ...]

    MINIGAME = MinigameId.PETANQUE
    EVENT_BITS = (
        PetanqueEvent.THROW | PetanqueEvent.LAND | PetanqueEvent.OUT | PetanqueEvent.UNDO
        | PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
    )
    BODY = struct.Struct(f"!{_TURN}{_JACK}B{_BALL * MAX_BALLS}")

    def _validate(self) -> None:
        if not 0 <= self.thrower < PLAYERS:
            raise ValueError(f"thrower must be in [0, {PLAYERS - 1}], got {self.thrower}")
        if not CHARGE_MIN <= self.charge <= CHARGE_MAX:
            raise ValueError(f"charge must be in [{CHARGE_MIN}, {CHARGE_MAX}], got {self.charge}")
        if not all(0 <= left <= BALLS_PER_SEAT for left in self.balls_left):
            raise ValueError(f"balls_left must be in [0, {BALLS_PER_SEAT}], got {self.balls_left}")
        if len(self.balls) > MAX_BALLS:
            raise ValueError(f"at most {MAX_BALLS} balls are in play, got {len(self.balls)}")
        if not all(0 <= ball.seat < PLAYERS for ball in self.balls):
            raise ValueError(f"every ball needs a seat in [0, {PLAYERS - 1}]")
        if not all(ball.z >= 0.0 for ball in self.balls):
            raise ValueError("no ball can be under the ground")

    def _body_values(self) -> tuple[BodyValue, ...]:
        jack = self.jack
        values: list[BodyValue] = [
            self.phase, self.thrower, self.aim, self.charge, *self.balls_left, jack.x, jack.y, jack.in_play,
            len(self.balls),
        ]
        for slot in range(MAX_BALLS):
            ball = self.balls[slot] if slot < len(self.balls) else EMPTY_BALL
            values += (ball.seat, ball.x, ball.y, ball.z)
        return tuple(values)

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        phase, thrower, aim, charge, first_left, second_left, jack_x, jack_y, in_play, count = values[:_FIXED_VALUES]
        numbers = [float(value) for value in values[_FIXED_VALUES:] if not isinstance(value, bytes)]
        balls: list[BallState] = []
        at = 0
        for _ in range(int(count)):
            seat, x, y, z = numbers[at:at + _BALL_VALUES]
            balls.append(BallState(int(seat), x, y, z))
            at += _BALL_VALUES
        return cls(
            header.tick, PetanqueEvent(header.events), header.score, header.outcome,
            Phase(int(phase)), int(thrower), float(aim), float(charge), (int(first_left), int(second_left)),
            JackState(float(jack_x), float(jack_y), bool(in_play)), tuple(balls),
        )
