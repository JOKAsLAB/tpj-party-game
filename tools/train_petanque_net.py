"""Train the petanque's neural network on simulated throws, write its weights to net.json, and
measure how near it stops a ball to where it was asked, against the formula.

Run from the repository root: python -m tools.train_petanque_net (a few minutes)
"""

import math
import random
import time
from collections.abc import Sequence

from party.minigames.petanque.net import NET_FILE, NetInverse, NeuralNet, encode, encode_throw
from party.minigames.petanque.search import CHARGE_TICKS, Inverse, LookAhead, Throw, formula_inverse, throw_toward
from party.minigames.petanque.simulation import AIM_LIMIT, STRAIGHT, Table
from party.minigames.petanque.state import BALLS_PER_SEAT, JackState

SEED: int = 37
TRAIN_THROWS: int = 3000  # throws simulated to learn from
TEST_THROWS: int = 500  # others, never learnt from, to measure on
TEST_SEED: int = SEED + 1
HIDDEN: tuple[int, ...] = (12, 12)  # neurons in each hidden layer
EPOCHS: int = 600  # passes over the training throws
RATE: float = 0.03  # how far each step of gradient descent moves the weights
REPORT_EVERY: int = 100  # epochs between two lines of the training's error
FORWARD_RUNS: int = 10_000
NS_PER_US: int = 1_000
PERCENTILE: float = 0.9
# The jack in a corner no throw reaches, and no stones: each ball stops where its throw alone takes it.
EMPTY: Table = Table(JackState(1.0, 1.0), (), 0, STRAIGHT, (BALLS_PER_SEAT, BALLS_PER_SEAT), 0)

type Point = tuple[float, float]
type Sample = tuple[Point, Throw]  # where the ball stopped, and the throw that stopped it there


def _stop(look: LookAhead, throw: Throw) -> Point | None:
    """Where a ball thrown alone stops; None if it left the field."""
    thinking = look.throw(EMPTY, throw)
    while True:
        try:
            next(thinking)
        except StopIteration as done:
            balls = done.value.balls
            return (balls[0].x, balls[0].y) if balls else None


def _samples(count: int, seed: int) -> list[Sample]:
    """`count` throws at random, each an aim within AIM_LIMIT and a whole number of ticks of
    charge, simulated on an empty field: where each stopped, and the throw that did it."""
    look, chance, samples = LookAhead(stones=()), random.Random(seed), []
    while len(samples) < count:
        throw = (chance.uniform(STRAIGHT - AIM_LIMIT, STRAIGHT + AIM_LIMIT), chance.randint(1, CHARGE_TICKS))
        stop = _stop(look, throw)
        if stop is not None:
            samples.append((stop, throw))
    return samples


def _train(samples: Sequence[Sample]) -> NeuralNet:
    """Stochastic gradient descent: EPOCHS passes over the samples, in a new random order each."""
    chance = random.Random(SEED)
    net = NeuralNet.at_random(HIDDEN, chance)
    order = [(encode(*stop), encode_throw(aim, ticks / CHARGE_TICKS)) for stop, (aim, ticks) in samples]
    for epoch in range(1, EPOCHS + 1):
        chance.shuffle(order)
        loss = sum(net.learn(inputs, targets, RATE) for inputs, targets in order) / len(order)
        if epoch % REPORT_EVERY == 0:
            print(f"epoch {epoch}: mean error {loss:.6f}")
    return net


def _misses(look: LookAhead, targets: Sequence[Point], inverse: Inverse) -> tuple[list[float], int]:
    """For each target, how far from it a ball stops when thrown as `inverse` says, with the
    controls' whole ticks: the error that matters in the game, in world units, sorted. And how
    many balls left the field instead, which have no distance."""
    misses, out = [], 0
    for x, y in targets:
        stop = _stop(look, throw_toward(STRAIGHT, x, y, inverse))
        if stop is None:
            out += 1
        else:
            misses.append(math.hypot(stop[0] - x, stop[1] - y))
    return sorted(misses), out


def main() -> None:
    started = time.perf_counter()
    train = _samples(TRAIN_THROWS, SEED)
    test = _samples(TEST_THROWS, TEST_SEED)
    seconds = time.perf_counter() - started
    print(f"{len(train)} throws to learn from and {len(test)} to test, simulated in {seconds:.0f} s")
    started = time.perf_counter()
    net = _train(train)
    print(f"trained in {time.perf_counter() - started:.0f} s")
    NET_FILE.write_text(net.to_json(), encoding="utf-8")
    look = LookAhead(stones=())
    targets = [stop for stop, _ in test]
    for name, inverse in (("formula", formula_inverse), ("network", NetInverse(net))):
        misses, out = _misses(look, targets, inverse)
        print(f"{name}: misses by {sum(misses) / len(misses):.2f} on average, "
              f"{misses[int(len(misses) * PERCENTILE)]:.2f} at the 90th percentile, {misses[-1]:.2f} at most; "
              f"{out} of {len(targets)} balls left the field")
    inputs = encode(*targets[0])
    started_ns = time.perf_counter_ns()
    for _ in range(FORWARD_RUNS):
        net.forward(inputs)
    print(f"one forward pass: {(time.perf_counter_ns() - started_ns) / FORWARD_RUNS / NS_PER_US:.1f} us")


if __name__ == "__main__":
    main()
