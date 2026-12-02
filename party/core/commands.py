"""Player commands: keyboard, AI and network produce the same ones."""

import struct
from abc import ABC, abstractmethod
from dataclasses import astuple, dataclass
from typing import ClassVar

from party.core.state import check_tick

AXIS_MIN: float = -1.0
AXIS_MAX: float = 1.0

_HEADER: struct.Struct = struct.Struct("!BI")  # type id, tick; network byte order


@dataclass(slots=True)
class PlayerIntent:
    """What one player wants right now. Commands write it; the minigame reads it each tick.
    PlayerIntent() is the neutral one, and the Neutral command puts it back on pause or focus
    loss, so a charge never stays stuck waiting for a Release."""

    move_x: float = 0.0
    move_y: float = 0.0
    turn: float = 0.0
    charging: bool = False
    released: bool = False
    undo: bool = False  # one tick: take back this player's last move, where the minigame allows it

    def reset(self) -> None:
        """Back to the neutral intent in place, without making a new object."""
        self.move_x = 0.0
        self.move_y = 0.0
        self.turn = 0.0
        self.charging = False
        self.released = False
        self.undo = False

    def clear_edges(self) -> None:
        """Forget one-tick events once the minigame has read them."""
        self.released = False
        self.undo = False


def _check_axis(name: str, value: float) -> None:
    if not AXIS_MIN <= value <= AXIS_MAX:
        raise ValueError(f"{name} must be in [{AXIS_MIN}, {AXIS_MAX}], got {value}")


@dataclass(frozen=True, slots=True)
class Command(ABC):
    """Command (P4 pp.3-7): a player's request as an object, the same whoever produced it."""

    tick: int

    TYPE_ID: ClassVar[int]
    PAYLOAD: ClassVar[struct.Struct]

    def __post_init__(self) -> None:
        check_tick(self.tick)
        self._validate()

    def _validate(self) -> None:
        """Check the fields after the tick; a command without fields has nothing to check."""

    @abstractmethod
    def execute(self, intent: PlayerIntent) -> None:
        """Apply the request to the player's intent."""

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20): type id, tick, then the fields after the tick."""
        return _HEADER.pack(self.TYPE_ID, self.tick) + self.PAYLOAD.pack(*astuple(self)[1:])


@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float

    TYPE_ID = 1
    PAYLOAD = struct.Struct("!ff")

    def _validate(self) -> None:
        _check_axis("x", self.x)
        _check_axis("y", self.y)

    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y


@dataclass(frozen=True, slots=True)
class Aim(Command):
    """Turn the aim; -1 is full speed one way, 1 the other. The minigame decides the speed."""

    turn: float

    TYPE_ID = 2
    PAYLOAD = struct.Struct("!f")

    def _validate(self) -> None:
        _check_axis("turn", self.turn)

    def execute(self, intent: PlayerIntent) -> None:
        intent.turn = self.turn


@dataclass(frozen=True, slots=True)
class Charge(Command):
    """Start charging a shot; the force grows while it lasts."""

    TYPE_ID = 3
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.charging = True


@dataclass(frozen=True, slots=True)
class Release(Command):
    """Let the charged shot go."""

    TYPE_ID = 4
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.charging = False
        intent.released = True


@dataclass(frozen=True, slots=True)
class Neutral(Command):
    """Let go of everything: stop, stop turning and drop a charge without shooting. The local
    controller sends it on pause or focus loss, when key releases can be lost."""

    TYPE_ID = 5
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.reset()


@dataclass(frozen=True, slots=True)
class Undo(Command):
    """Take back this player's last move, for one tick: the minigame decides what that is and
    whether it may (the undo of the Command pattern, P4 p.7). A minigame without an undo ignores it."""

    TYPE_ID = 6
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.undo = True


COMMAND_TYPES: tuple[type[Command], ...] = (Move, Aim, Charge, Release, Neutral, Undo)
_BY_TYPE_ID: dict[int, type[Command]] = {command.TYPE_ID: command for command in COMMAND_TYPES}


def unpack_command(data: bytes, offset: int = 0) -> tuple[Command, int]:
    """Read one command at `offset`; returns it and the offset of whatever follows."""
    if offset < 0:
        raise ValueError(f"offset must not be negative, got {offset}")
    if len(data) < offset + _HEADER.size:
        raise ValueError("truncated command header")
    type_id, tick = _HEADER.unpack_from(data, offset)
    command_type = _BY_TYPE_ID.get(type_id)
    if command_type is None:
        raise ValueError(f"unknown command type {type_id}")
    payload_offset = offset + _HEADER.size
    end = payload_offset + command_type.PAYLOAD.size
    if len(data) < end:
        raise ValueError(f"truncated {command_type.__name__} payload")
    return command_type(tick, *command_type.PAYLOAD.unpack_from(data, payload_offset)), end
