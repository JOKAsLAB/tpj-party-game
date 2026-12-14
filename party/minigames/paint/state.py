"""Pinta snapshot: what the renderer, the AI and the other PC need from one tick."""

import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.minigame import PLAYERS
from party.core.state import BodyValue, Header, MinigameId, ScoreKind, State
from party.minigames.paint.shots import SHOTS

COLUMNS: int = 40  # the floor is a grid of cells, 40 across
ROWS: int = 30  # and 30 down
CELLS: int = COLUMNS * ROWS  # each one byte in the state: who painted it last
NO_PAINT: int = 0  # a bare cell; seat s paints with `paint_of(s)`
MAX_BALLS_PER_SEAT: int = 4  # balls of one seat in the air at once
MAX_BALLS: int = MAX_BALLS_PER_SEAT * PLAYERS  # the state has a slot for each
MAX_DROPS: int = 16  # drops in the air at once; with them, the kinds of shot and the pick-up the state fits one datagram
NO_PICKUP: int = 255  # the kind byte of the pick-up slot when the floor has none
OPEN_SEED: int = 0  # the seed of the arena with no blocks: the tests' floor, and a plain one
MAX_SEED: int = 2**32 - 1  # a seed travels in four bytes
USUAL_SHOT: int = 0  # the kind of shot a player holds unless it took a pick-up: the first in SHOTS
FULL_CHARGE: float = 1.0  # a charge held this far reaches the furthest; holding longer adds nothing

_PLAYER: str = "4fB"  # x, y, aim, charge, kind of shot
_BALL: str = "B3fB"  # seat, x, y, z, kind of shot
_PICKUP: str = "B2H"  # kind of shot (NO_PICKUP if none), x, y in whole world units
_SEED: str = "I"  # the arena's seed: the blocks come from it, so they never travel (ADR 0046)
_DROP: str = "B2HB"  # seat, x, y, z, in whole world units: 6 bytes, where floats would take 13


def paint_of(seat: int) -> int:
    """The byte a cell holds once `seat` has painted it: 1 for seat 0, 2 for seat 1."""
    return seat + 1


@dataclass(frozen=True, slots=True)
class Ink:
    """Flyweight (P4 pp.8-11): what every cell of one paint has in common, kept once and shared by
    all of them. The floor holds no Ink per cell, only a byte, the index of its Ink in INKS, as the
    map of the slide holds a reference to one of three terrains. `owner` is the seat the cell counts
    for, or None for the bare floor."""

    byte: int
    owner: int | None


INKS: tuple[Ink, ...] = (Ink(NO_PAINT, None), *(Ink(paint_of(seat), seat) for seat in range(PLAYERS)))  # by byte


class PaintEvent(IntFlag):
    """What happened this tick, one bit each: on a tick with either, the floor is copied anew."""

    SPLAT = 1  # a ball landed and painted the floor
    DRIP = 2  # a drop of a splash landed and painted the floor


@dataclass(frozen=True, slots=True)
class PlayerState:
    """A player's centre, where it aims (radians, clockwise on screen from the right) and how far
    its charge has got, from 0 (a tap) to FULL_CHARGE, and the kind of shot it holds (its place in
    SHOTS.prototypes; USUAL_SHOT unless it took a pick-up)."""

    x: float
    y: float
    aim: float
    charge: float
    shot: int = USUAL_SHOT


@dataclass(frozen=True, slots=True)
class BallState:
    """A ball in the air: whose it is, where its shadow is on the floor, how high it flies, and its
    kind of shot, which says how big it is."""

    seat: int
    x: float
    y: float
    z: float
    kind: int = USUAL_SHOT


EMPTY_BALL: BallState = BallState(0, 0.0, 0.0, 0.0)  # fills the slots of the balls that are not in the air


@dataclass(frozen=True, slots=True)
class PickupState:
    """A kind of shot waiting on the floor for a player to walk over it, where it waits in whole
    world units, as the drops."""

    kind: int
    x: int
    y: int


@dataclass(frozen=True, slots=True)
class DropState:
    """A drop of a splash in the air, as a ball is, but in whole world units: a drop is a dot on
    the screen, and whole numbers take a third of the room in the datagram."""

    seat: int
    x: int
    y: int
    z: int


EMPTY_DROP: DropState = DropState(0, 0, 0, 0)  # fills the slots of the drops that are not in the air


@dataclass(frozen=True, slots=True)
class PaintState(State[PaintEvent]):
    """The players, the time left, the balls and the drops in the air and the floor. The score is
    each seat's share of the floor, in percent (ADR 0037). The floor is packed whole, one byte a cell
    (ADR 0038); over the network, the PaintCodec sends only the cells that changed, and the whole
    floor once a second, so the whole state must still fit a datagram (ADR 0048). The balls take
    a slot each, MAX_BALLS in all, and the drops MAX_DROPS, so the state has the same size every
    tick; a count says how many are real (ADR 0040). The pick-up on the floor, if any, comes last, so the states
    made before it existed still read the same (ADR 0043)."""

    players: tuple[PlayerState, PlayerState]
    ticks_left: int
    balls: tuple[BallState, ...]
    drops: tuple[DropState, ...]
    floor: bytes
    pickup: PickupState | None = None
    seed: int = OPEN_SEED

    MINIGAME = MinigameId.PAINT
    EVENT_BITS = PaintEvent.SPLAT | PaintEvent.DRIP
    # two players, the ticks left, the count of balls and every ball's slot, the same for the drops, then the floor
    BODY = struct.Struct(f"!{_PLAYER * PLAYERS}IB{_BALL * MAX_BALLS}B{_DROP * MAX_DROPS}{_PICKUP}{_SEED}{CELLS}s")
    SCORE_KIND = ScoreKind.PERCENT

    def _validate(self) -> None:
        if self.ticks_left < 0:
            raise ValueError(f"ticks_left must not be negative, got {self.ticks_left}")
        if len(self.balls) > MAX_BALLS:
            raise ValueError(f"at most {MAX_BALLS} balls fly at once, got {len(self.balls)}")
        if not all(0 <= ball.seat < PLAYERS for ball in self.balls):
            raise ValueError(f"every ball needs a seat in [0, {PLAYERS - 1}]")
        if len(self.drops) > MAX_DROPS:
            raise ValueError(f"at most {MAX_DROPS} drops fly at once, got {len(self.drops)}")
        if not all(0 <= drop.seat < PLAYERS for drop in self.drops):
            raise ValueError(f"every drop needs a seat in [0, {PLAYERS - 1}]")
        kinds = [player.shot for player in self.players] + [ball.kind for ball in self.balls]
        if self.pickup is not None:
            kinds.append(self.pickup.kind)
        if not all(0 <= kind < len(SHOTS.prototypes) for kind in kinds):
            raise ValueError(f"every kind of shot must be in [0, {len(SHOTS.prototypes) - 1}], got {kinds}")
        if not OPEN_SEED <= self.seed <= MAX_SEED:
            raise ValueError(f"the seed must be in [{OPEN_SEED}, {MAX_SEED}], got {self.seed}")
        if len(self.floor) != CELLS:
            raise ValueError(f"the floor has {CELLS} cells, got {len(self.floor)}")
        if max(self.floor) > paint_of(PLAYERS - 1):
            raise ValueError(f"unknown paint {max(self.floor)} on the floor")

    def _body_values(self) -> tuple[BodyValue, ...]:
        values: list[BodyValue] = []
        for player in self.players:
            values += (player.x, player.y, player.aim, player.charge, player.shot)
        values += (self.ticks_left, len(self.balls))
        for slot in range(MAX_BALLS):
            ball = self.balls[slot] if slot < len(self.balls) else EMPTY_BALL
            values += (ball.seat, ball.x, ball.y, ball.z, ball.kind)
        values.append(len(self.drops))
        for slot in range(MAX_DROPS):
            drop = self.drops[slot] if slot < len(self.drops) else EMPTY_DROP
            values += (drop.seat, drop.x, drop.y, drop.z)
        pickup = self.pickup
        values += (NO_PICKUP, 0, 0) if pickup is None else (pickup.kind, pickup.x, pickup.y)
        values.append(self.seed)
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
            x, y, aim, charge, shot = numbers[at:at + 5]
            players.append(PlayerState(x, y, aim, charge, int(shot)))
            at += 5
        ticks_left, count = int(numbers[at]), int(numbers[at + 1])
        at += 2
        balls: list[BallState] = []
        for _ in range(count):
            seat, x, y, z, kind = numbers[at:at + 5]
            balls.append(BallState(int(seat), x, y, z, int(kind)))
            at += 5
        at += 5 * (MAX_BALLS - count)  # past the empty slots
        count = int(numbers[at])
        at += 1
        drops: list[DropState] = []
        for _ in range(count):
            seat, x, y, z = numbers[at:at + 4]
            drops.append(DropState(int(seat), int(x), int(y), int(z)))
            at += 4
        at += 4 * (MAX_DROPS - count)
        kind, x, y = (int(value) for value in numbers[at:at + 3])
        pickup = None if kind == NO_PICKUP else PickupState(kind, x, y)
        seed = int(numbers[at + 3])
        return cls(
            header.tick, PaintEvent(header.events), header.score, header.outcome,
            (players[0], players[1]), ticks_left, tuple(balls), tuple(drops), floor, pickup, seed,
        )
