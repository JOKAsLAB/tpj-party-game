"""Cost of a physics step with many bodies: every pair tested (the world of an older commit) against
the broad phase with a uniform grid (the working tree), and the grid alone with other cell sizes.

Run from the repository root: python -m tools.measure_broadphase
Against another commit: python -m tools.measure_broadphase --rev <commit>
"""

import argparse
import random
import statistics
import subprocess
import time
import types

from party.physics import world as working_world
from party.physics.body import Body, Circle, Polygon
from party.physics.broadphase import UniformGrid

BEFORE_REV: str = "0cfeb60"  # a commit of main whose world still tests every pair
WORLD_PATH: str = "party/physics/world.py"
ARENA_WIDTH: float = 800.0  # world units: the hockey's arena
ARENA_HEIGHT: float = 600.0
WALL_THICKNESS: float = 40.0
BALL_RADIUS: float = 6.0  # world units: about a paint drop
MAX_SPEED: float = 300.0  # world units per second on each axis: a ball crosses the arena in a few seconds
BODY_COUNTS: tuple[int, ...] = (10, 50, 100, 200, 500, 1000)
CELL_SIZES: tuple[float, ...] = (8.0, 16.0, 32.0, 64.0, 128.0, 256.0)
SWEEP_COUNT: int = 500  # bodies in the cell size sweep
STEP: float = 1 / 60
STEPS: int = 60  # one second of play per repeat
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
SEED: int = 1
NS_PER_US: int = 1_000


def _world_class(rev: str) -> type:
    """The PhysicsWorld of commit `rev`: its world.py read with git show and run as a module. It
    imports the body and the collision of the working tree, which the broad phase did not change."""
    source = subprocess.run(
        ["git", "show", f"{rev}:{WORLD_PATH}"], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    module = types.ModuleType(f"world_at_{rev}")
    exec(compile(source, f"{rev}:{WORLD_PATH}", "exec"), module.__dict__)
    return module.PhysicsWorld


def _walls() -> list[Body]:
    """Four static walls round the arena, so the balls bounce inside it."""
    half = WALL_THICKNESS / 2

    def box(width: float, height: float, x: float, y: float) -> Body:
        w, h = width / 2, height / 2
        return Body(Polygon(((-w, -h), (w, -h), (w, h), (-w, h))), x, y, is_static=True)

    across, down = ARENA_WIDTH + 2 * WALL_THICKNESS, ARENA_HEIGHT
    return [
        box(across, WALL_THICKNESS, ARENA_WIDTH / 2, -half),
        box(across, WALL_THICKNESS, ARENA_WIDTH / 2, ARENA_HEIGHT + half),
        box(WALL_THICKNESS, down, -half, ARENA_HEIGHT / 2),
        box(WALL_THICKNESS, down, ARENA_WIDTH + half, ARENA_HEIGHT / 2),
    ]


def _balls(count: int) -> list[Body]:
    """`count` balls at random places and speeds, the same for the same seed."""
    rng = random.Random(SEED)
    return [
        Body(
            Circle(BALL_RADIUS),
            rng.uniform(BALL_RADIUS, ARENA_WIDTH - BALL_RADIUS),
            rng.uniform(BALL_RADIUS, ARENA_HEIGHT - BALL_RADIUS),
            rng.uniform(-MAX_SPEED, MAX_SPEED),
            rng.uniform(-MAX_SPEED, MAX_SPEED),
        )
        for _ in range(count)
    ]


def _step_us(world_class: type, count: int) -> float:
    """Microseconds per step, the fastest of REPEATS seconds of play from the same start."""
    results: list[float] = []
    for _ in range(REPEATS):
        world = world_class()
        for body in _walls() + _balls(count):
            world.add(body)
        started = time.perf_counter_ns()
        for _ in range(STEPS):
            world.step(STEP)
        results.append((time.perf_counter_ns() - started) / STEPS / NS_PER_US)
    return min(results)


def _pairs(count: int, cell_size: float) -> tuple[int, float]:
    """How many pairs the narrow phase gets from the grid at the start, and microseconds to fill the
    grid and find them (the median of REPEATS)."""
    bodies = _walls() + _balls(count)
    grid = UniformGrid(cell_size)
    found = 0
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        grid.clear()
        for body in bodies:
            grid.add_shape(body.shape, body.x, body.y, body.angle, 0.0)
        found = grid.find_pairs()
        results.append((time.perf_counter_ns() - started) / NS_PER_US)
    return found, statistics.median(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rev", default=BEFORE_REV, help="the commit whose world tests every pair")
    rev = parser.parse_args().rev
    before = _world_class(rev)
    after = working_world.PhysicsWorld
    walls = len(_walls())
    print(f"step: every pair (commit {rev}) against the grid of {working_world.CELL_SIZE:g} (working tree);")
    print(f"{walls} walls plus the balls, fastest of {REPEATS} x {STEPS} steps")
    print("balls | every pair (us) | grid (us) | pairs tested: every pair -> grid")
    for count in BODY_COUNTS:
        total = count + walls
        every_pair = total * (total - 1) // 2
        found, _ = _pairs(count, working_world.CELL_SIZE)
        print(f"{count:5d} | {_step_us(before, count):15.1f} | {_step_us(after, count):9.1f} | "
              f"{every_pair} -> {found}")
    print()
    print(f"grid alone with {SWEEP_COUNT} balls: fill it and find the pairs, median of {REPEATS}")
    print("cell size | us | pairs")
    for size in CELL_SIZES:
        found, us = _pairs(SWEEP_COUNT, size)
        print(f"{size:9g} | {us:7.1f} | {found}")


if __name__ == "__main__":
    main()
