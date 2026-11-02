"""The power-ups' little language: a stack VM that runs each power-up's effect, written as data."""

from collections.abc import Sequence
from enum import IntEnum
from typing import Any, Protocol


class Op(IntEnum):
    """The instructions. PUSH is followed in the code by the number it pushes."""

    PUSH = 1
    MUL = 2
    PUCK_VX = 3
    PUCK_VY = 4
    SET_PUCK_VELOCITY = 5
    HITTER = 6
    RIVAL = 7
    SET_PADDLE_SPEED = 8


STACK_EFFECTS: dict[Op, tuple[int, int]] = {  # how many values each instruction takes, and gives
    Op.PUSH: (0, 1),
    Op.MUL: (2, 1),
    Op.PUCK_VX: (0, 1),
    Op.PUCK_VY: (0, 1),
    Op.SET_PUCK_VELOCITY: (2, 0),
    Op.HITTER: (0, 1),
    Op.RIVAL: (0, 1),
    Op.SET_PADDLE_SPEED: (3, 0),
}


class PowerUpTarget(Protocol):
    """What a program may read and change in the match: the only door from the VM to the game."""

    def puck_vx(self) -> float: ...

    def puck_vy(self) -> float: ...

    def set_puck_velocity(self, vx: float, vy: float) -> None: ...

    def hitter(self) -> int: ...

    def rival(self) -> int: ...

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None: ...


def assemble(source: Sequence[Any]) -> tuple[float, ...]:
    """Turn a program written with names, as in the JSON file, into bytecode: each instruction's
    number, with PUSH followed by its literal. It also counts the stack, so a program that would
    take from an empty stack, or leave values behind, is refused now and not in the middle of a
    match."""
    code: list[float] = []
    depth = 0
    for item in source:
        name, literal = (item[0], item[1:]) if isinstance(item, list) else (item, [])
        if name not in Op.__members__:
            raise ValueError(f"unknown instruction {name!r}")
        op = Op[name]
        if (op is Op.PUSH) != (len(literal) == 1):
            raise ValueError(f"{name} takes {'one number' if op is Op.PUSH else 'no number'}, got {literal}")
        code.append(op)
        code.extend(float(value) for value in literal)
        takes, gives = STACK_EFFECTS[op]
        if depth < takes:
            raise ValueError(f"{name} takes {takes} values from a stack of {depth}")
        depth += gives - takes
    if depth != 0:
        raise ValueError(f"the program leaves {depth} values on the stack")
    return tuple(code)


def run(code: Sequence[float], target: PowerUpTarget) -> None:
    """Bytecode (P4 p.27): a virtual machine reads the instructions one by one and works on a
    stack of numbers. Queries push what they read from the match; changes pop what they need."""
    stack: list[float] = []
    position = 0
    while position < len(code):
        op = Op(int(code[position]))
        position += 1
        match op:
            case Op.PUSH:
                stack.append(code[position])
                position += 1
            case Op.MUL:
                right, left = stack.pop(), stack.pop()
                stack.append(left * right)
            case Op.PUCK_VX:
                stack.append(target.puck_vx())
            case Op.PUCK_VY:
                stack.append(target.puck_vy())
            case Op.SET_PUCK_VELOCITY:
                vy, vx = stack.pop(), stack.pop()
                target.set_puck_velocity(vx, vy)
            case Op.HITTER:
                stack.append(target.hitter())
            case Op.RIVAL:
                stack.append(target.rival())
            case Op.SET_PADDLE_SPEED:
                seconds, scale, player = stack.pop(), stack.pop(), stack.pop()
                target.set_paddle_speed(int(player), scale, seconds)
