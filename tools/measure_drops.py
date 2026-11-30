"""The drops of the Pinta three ways, under the same rules: the Entity Component System of arrays the
game uses (party/minigames/paint/drops.py), a pygame Sprite per drop in a sprite Group, and a plain
Python object per drop in a list. Then the cost of the Pinta itself, a tick and a frame.

Run from the repository root: python -m tools.measure_drops
"""

import math
import os
import random
import time
import tracemalloc
from collections.abc import Callable

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # the frame is drawn off screen, with no window

import pygame

from party.app import WINDOW_SIZE
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.minigames.paint.ai import PaintAI
from party.minigames.paint.drops import Drops, fly, land
from party.minigames.paint.renderer import PaintRenderer
from party.minigames.paint.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    DROP_LAUNCH_SPEED,
    DROP_SPEED,
    MATCH_TICKS,
    PaintSimulation,
)
from party.minigames.paint.state import PaintState
from party.physics.world import GRAVITY, time_to_land

COUNTS: tuple[int, ...] = (18, 100, 1_000, 10_000)  # drops in the air at once; 18 was the game's MAX_DROPS, 16 now
TICKS: int = 300  # five seconds of play for each count
REPEATS: int = 3  # the fastest repeat is the one least disturbed by the rest of the PC
FRAMES: int = 2_000
SEED: int = 25  # the same drops for the three ways, every run
SPAWNS: int = 4_096  # drops made beforehand, used in turn: the timing does not include the random numbers
DT: float = TICK_NS / 1e9
NS_PER_US: int = 1_000

Spawn = tuple[int, float, float, float, float, float]  # seat, x, y, vx, vy, vz: the arguments of Drops.add


class Landings:
    """The paint of the measurement: it only counts the landings and sums where they were, so the
    three ways can be checked to land the same drops in the same places."""

    __slots__ = ("count", "sum")

    def __init__(self) -> None:
        self.count: int = 0
        self.sum: float = 0.0

    def __call__(self, x: float, y: float, seat: int) -> None:
        self.count += 1
        self.sum += x + y + seat


class SpriteDrop(pygame.sprite.Sprite):
    """A drop as a pygame Sprite, the usual way with pygame: an object per drop with its own
    `update`, in a Group that calls it for each. The flight is the same as `fly` and `land`."""

    def __init__(self, seat: int, x: float, y: float, vx: float, vy: float, vz: float) -> None:
        super().__init__()
        self.seat, self.x, self.y, self.z = seat, x, y, 0.0
        self.vx, self.vy, self.vz = vx, vy, vz

    def update(self, gravity: float, dt: float, paint: Landings) -> None:
        fall = gravity * dt
        height = self.z + (self.vz - fall / 2.0) * dt
        if height > 0.0:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.z = height
            self.vz -= fall
            return
        time_left = time_to_land(self.z, self.vz, gravity)
        paint(self.x + self.vx * time_left, self.y + self.vy * time_left, self.seat)
        self.kill()


class ObjectDrop:
    """A drop as a plain Python object, with slots and no pygame: what an object per drop costs
    without the Sprite's own work."""

    __slots__ = ("seat", "x", "y", "z", "vx", "vy", "vz")

    def __init__(self, seat: int, x: float, y: float, vx: float, vy: float, vz: float) -> None:
        self.seat, self.x, self.y, self.z = seat, x, y, 0.0
        self.vx, self.vy, self.vz = vx, vy, vz

    def update(self, gravity: float, dt: float, paint: Landings) -> bool:
        """One step of flight; True once the drop has landed and painted."""
        fall = gravity * dt
        height = self.z + (self.vz - fall / 2.0) * dt
        if height > 0.0:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.z = height
            self.vz -= fall
            return False
        time_left = time_to_land(self.z, self.vz, gravity)
        paint(self.x + self.vx * time_left, self.y + self.vy * time_left, self.seat)
        return True


def _spawns() -> list[Spawn]:
    """Drops as a splash makes them, from random spots, in random directions, each leaving at a
    random share of the game's upward speed, so they land on different ticks."""
    chance = random.Random(SEED)
    spawns: list[Spawn] = []
    for _ in range(SPAWNS):
        angle = chance.uniform(0.0, math.tau)
        spawns.append((
            chance.randrange(2), chance.uniform(0.0, ARENA_WIDTH), chance.uniform(0.0, ARENA_HEIGHT),
            DROP_SPEED * math.cos(angle), DROP_SPEED * math.sin(angle),
            DROP_LAUNCH_SPEED * chance.uniform(0.5, 1.5),
        ))
    return spawns


Run = Callable[[int, list[Spawn], Landings], None]  # keeps `count` drops in the air for TICKS ticks


def run_arrays(count: int, spawns: list[Spawn], paint: Landings) -> None:
    drops = Drops(count)
    made = 0
    for tick in range(TICKS + 1):
        while drops.count < count:  # a new drop for each one that landed
            drops.add(*spawns[made % SPAWNS])
            made += 1
        if tick == TICKS:
            return
        fly(drops, GRAVITY, DT)
        land(drops, paint)


def run_sprites(count: int, spawns: list[Spawn], paint: Landings) -> None:
    group: pygame.sprite.Group[SpriteDrop] = pygame.sprite.Group()
    made = 0
    for tick in range(TICKS + 1):
        while len(group) < count:
            group.add(SpriteDrop(*spawns[made % SPAWNS]))
            made += 1
        if tick == TICKS:
            return
        group.update(GRAVITY, DT, paint)


def run_objects(count: int, spawns: list[Spawn], paint: Landings) -> None:
    drops: list[ObjectDrop] = []
    made = 0
    for tick in range(TICKS + 1):
        while len(drops) < count:
            drops.append(ObjectDrop(*spawns[made % SPAWNS]))
            made += 1
        if tick == TICKS:
            return
        drops = [drop for drop in drops if not drop.update(GRAVITY, DT, paint)]


WAYS: dict[str, Run] = {"ECS, arrays": run_arrays, "Sprite + Group": run_sprites, "objects, list": run_objects}


def _tick_us(run: Run, count: int, spawns: list[Spawn]) -> tuple[float, Landings]:
    """Microseconds per tick, the fastest repeat, and the landings of the last repeat."""
    best = math.inf
    paint = Landings()
    for _ in range(REPEATS):
        paint = Landings()
        started = time.perf_counter_ns()
        run(count, spawns, paint)
        best = min(best, (time.perf_counter_ns() - started) / TICKS / NS_PER_US)
    return best, paint


def _bytes_per_drop(run: Run, count: int, spawns: list[Spawn]) -> float:
    """Memory that holds `count` drops, per drop: what one tick of `run` keeps alive, measured
    with tracemalloc, which counts the memory Python itself allocates."""
    tracemalloc.start()
    before, _ = tracemalloc.get_traced_memory()
    held: object
    if run is run_arrays:
        drops = Drops(count)
        for made in range(count):
            drops.add(*spawns[made % SPAWNS])
        held = drops
    elif run is run_sprites:
        group: pygame.sprite.Group[SpriteDrop] = pygame.sprite.Group()
        for made in range(count):
            group.add(SpriteDrop(*spawns[made % SPAWNS]))
        held = group
    else:
        held = [ObjectDrop(*spawns[made % SPAWNS]) for made in range(count)]
    after, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del held
    return (after - before) / count


def _game_tick_us() -> float:
    """A whole match of the Pinta, the AI against the AI, through the game loop: microseconds per
    tick, the fastest repeat."""
    best = math.inf
    for _ in range(REPEATS):
        loop: GameLoop[PaintState] = GameLoop(PaintSimulation(), (PaintAI(0), PaintAI(1)), FixedStep())
        started = time.perf_counter_ns()
        for _ in range(MATCH_TICKS - 1):
            loop.advance(TICK_NS)
        best = min(best, (time.perf_counter_ns() - started) / (MATCH_TICKS - 1) / NS_PER_US)
    return best


def _game_draw_us() -> float:
    """A frame of the Pinta halfway through a match, the AI against the AI, on an off-screen
    surface: microseconds, the fastest repeat."""
    pygame.init()
    surface = pygame.Surface(WINDOW_SIZE)
    loop: GameLoop[PaintState] = GameLoop(PaintSimulation(), (PaintAI(0), PaintAI(1)), FixedStep())
    for _ in range(MATCH_TICKS // 2):
        loop.advance(TICK_NS)
    renderer = PaintRenderer()
    renderer.draw(surface, loop.previous, loop.current, 0.5)  # the floor painted once, as the first frame
    best = math.inf
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for _ in range(FRAMES):
            renderer.draw(surface, loop.previous, loop.current, 0.5)
        best = min(best, (time.perf_counter_ns() - started) / FRAMES / NS_PER_US)
    return best


def main() -> None:
    spawns = _spawns()
    print(f"Drops in the air at once, {TICKS} ticks, the fastest of {REPEATS}: microseconds per tick")
    print(f"{'drops':>7}" + "".join(f"{way:>17}" for way in WAYS) + "   same landings")
    for count in COUNTS:
        results = [_tick_us(run, count, spawns) for run in WAYS.values()]
        same = all(
            paint.count == results[0][1].count and math.isclose(paint.sum, results[0][1].sum) for _, paint in results
        )
        print(f"{count:>7}" + "".join(f"{us:>17.1f}" for us, _ in results) + f"   {'yes' if same else 'NO'}")
    count = COUNTS[-1]
    print(f"\nMemory per drop, {count} drops: " + ", ".join(
        f"{way} {_bytes_per_drop(run, count, spawns):.0f} B" for way, run in WAYS.items()
    ))
    print(f"\nThe Pinta, the AI against the AI: a tick {_game_tick_us():.1f} us, a frame {_game_draw_us():.1f} us")


if __name__ == "__main__":
    main()
