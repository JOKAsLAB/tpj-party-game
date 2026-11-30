"""Paint drops as an Entity Component System: the components in arrays, the systems as functions."""

from array import array
from collections.abc import Callable

from party.physics.world import time_to_land

Paint = Callable[[float, float, int], None]  # what a landing does, given where it lands and the drop's seat


class Drops:
    """The drops of paint in the air, as an Entity Component System with data oriented design (P9
    pp.7-8). A drop is an entity, and an entity is only a number: drop i is whatever sits at index i
    of the component arrays. Each component is one `array` of one type that holds that field of
    every drop side by side, as raw numbers (8 bytes a float), not as an object each: the data the
    systems run over is packed together, which is the point of data oriented design. The systems are
    `fly` and `land`, functions over the arrays of every live drop. The live drops are the first
    `count` of each array: the arrays are made once, `capacity` long, and a drop that leaves takes
    the last one's place, so no tick makes or frees an object (CLAUDE.md, hot paths)."""

    __slots__ = ("count", "seat", "x", "y", "z", "vx", "vy", "vz")

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError(f"the drops need room for one at least, got {capacity}")
        self.count: int = 0  # the live drops are 0 .. count - 1
        self.seat: array[int] = array("B", bytes(capacity))  # whose paint the drop is
        self.x: array[float] = array("d", [0.0]) * capacity  # over the floor, world units
        self.y: array[float] = array("d", [0.0]) * capacity
        self.z: array[float] = array("d", [0.0]) * capacity  # height above the floor
        self.vx: array[float] = array("d", [0.0]) * capacity  # world units per second
        self.vy: array[float] = array("d", [0.0]) * capacity
        self.vz: array[float] = array("d", [0.0]) * capacity  # upwards

    @property
    def capacity(self) -> int:
        """How many drops fit at once."""
        return len(self.seat)

    def add(self, seat: int, x: float, y: float, vx: float, vy: float, vz: float) -> bool:
        """A new drop on the floor at (x, y), leaving upwards at `vz`. Returns False, and adds
        nothing, when the arrays are full. It must go up: a drop on the floor with no speed upwards
        is one that has landed, and `land` would take it at once."""
        if vz <= 0.0:
            raise ValueError(f"a drop leaves the floor upwards, got vz={vz}")
        index = self.count
        if index == self.capacity:
            return False
        self.seat[index] = seat
        self.x[index], self.y[index], self.z[index] = x, y, 0.0
        self.vx[index], self.vy[index], self.vz[index] = vx, vy, vz
        self.count = index + 1
        return True

    def remove(self, index: int) -> None:
        """Drop `index` leaves: the last live drop moves into its place, so the live drops stay
        the first `count`, with no gap, and nothing is shifted along."""
        last = self.count - 1
        self.seat[index] = self.seat[last]
        self.x[index], self.y[index], self.z[index] = self.x[last], self.y[last], self.z[last]
        self.vx[index], self.vy[index], self.vz[index] = self.vx[last], self.vy[last], self.vz[last]
        self.count = last


def fly(drops: Drops, gravity: float, dt: float) -> None:
    """Flight system: every live drop moves one step along its arc (ballistics, ficha). The
    formulas are the exact ones of the physics world's flight (ADR 0036): with a constant gravity,
    z + (vz - g·dt/2)·dt and vz - g·dt, so a drop lands where it would whatever dt is. A drop that
    reaches the floor in this step moves only up to the moment it lands, `time_to_land`, and stays
    there with no height and no speed upwards, for `land` to take."""
    x, y, z, vx, vy, vz = drops.x, drops.y, drops.z, drops.vx, drops.vy, drops.vz
    fall = gravity * dt
    for index in range(drops.count):
        height = z[index] + (vz[index] - fall / 2.0) * dt
        if height > 0.0:
            x[index] += vx[index] * dt
            y[index] += vy[index] * dt
            z[index] = height
            vz[index] -= fall
        else:
            time = time_to_land(z[index], vz[index], gravity)
            x[index] += vx[index] * time
            y[index] += vy[index] * time
            z[index] = 0.0
            vz[index] = 0.0


def land(drops: Drops, paint: Paint) -> int:
    """Landing system: every drop on the floor paints where it is and leaves. It goes from the last
    drop to the first, so the drop that takes a removed one's place has been looked at already.
    Returns how many landed."""
    z, vz = drops.z, drops.vz
    landed = 0
    for index in range(drops.count - 1, -1, -1):
        if z[index] == 0.0 and vz[index] == 0.0:
            paint(drops.x[index], drops.y[index], drops.seat[index])
            drops.remove(index)
            landed += 1
    return landed
