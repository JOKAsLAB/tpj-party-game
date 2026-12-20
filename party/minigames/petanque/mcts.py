"""The petanque AI's easy level: Monte Carlo Tree Search over the same throws as MINIMAX."""

import math
import random
from collections.abc import Generator, Sequence

from party.minigames.petanque.ai import Thinking
from party.minigames.petanque.search import (
    Inverse,
    LookAhead,
    SearchPlanner,
    Throw,
    formula_inverse,
    release_plan,
    target_points,
    throw_toward,
    throws,
    voids,
)
from party.minigames.petanque.simulation import Table, score_round
from party.minigames.petanque.state import PetanqueState
from party.minigames.petanque.stones import STONES, Stone

ITERATIONS: int = 60  # rounds of the four phases a plan runs: 3.3 s of thinking on average, measured
# UCB1's constant: how much a child seldom tried is worth trying again. Under the usual √2: with 60
# iterations for 10 throws, a search that explores more tries each throw about the same.
EXPLORATION: float = 0.7
ROLLOUT_SPREAD: float = 60.0  # world units round the jack where a rollout's random throw is aimed
SEED: int = 36  # the planner's own random numbers: the same match plays the same way
WIN: float = 1.0  # the rewards of a round: won, lost, or with no points for either seat
LOSS: float = 0.0
DRAW: float = 0.5
NO_CHOICE: int = -1  # MctsTargets.chosen while no search has shown its throw


def reward(table: Table, seat: int) -> float:
    """What a round that ended at `table` is worth to `seat`: WIN if it took the points, LOSS if
    the other seat did, DRAW if nobody did, as with the jack off the field."""
    if not table.jack.in_play:
        return DRAW
    holder, _ = score_round(table.jack, table.balls)
    if holder is None:
        return DRAW
    return WIN if holder == seat else LOSS


def random_throw(table: Table, chance: random.Random, inverse: Inverse = formula_inverse) -> Throw:
    """A throw at random for a rollout: at a point drawn evenly from a disc of ROLLOUT_SPREAD round
    the jack. Fully random aims and charges seldom come near the jack, and a rollout of such throws
    would say nothing about the table."""
    reach = ROLLOUT_SPREAD * math.sqrt(chance.random())  # the square root spreads the points evenly over the disc
    angle = chance.uniform(0.0, math.tau)
    x, y = table.jack.x + reach * math.cos(angle), table.jack.y + reach * math.sin(angle)
    return throw_toward(table.aim, x, y, inverse)


class Node:
    """A table in the search tree: the throws from it not yet tried, its children with the throw
    that leads to each, how many rollouts went through it and the reward they added up, for the
    root's seat."""

    __slots__ = ("table", "untried", "children", "visits", "total")

    def __init__(self, table: Table, untried: Sequence[Throw]) -> None:
        self.table: Table = table
        self.untried: list[Throw] = list(untried)
        self.children: list[tuple[Throw, Node]] = []
        self.visits: int = 0
        self.total: float = 0.0

    def ucb(self, parent_visits: int, for_seat: bool) -> float:
        """UCB1, the selection rule (not in the slides): the mean reward, from the point of view of
        whoever throws at the parent, plus EXPLORATION times √(ln N / n), large for a child tried
        seldom. `for_seat`: the root's seat throws at the parent, and wants the reward high."""
        mean = self.total / self.visits
        return (mean if for_seat else 1.0 - mean) + EXPLORATION * math.sqrt(math.log(parent_visits) / self.visits)


class MctsTargets:
    """What the last search looked at from its root, for the debug view to draw, as the Pinta's
    AIPaths (ADR 0047): the point each throw tried there aims to stop at, how many rollouts went
    through it, and which one was played (an index into `points`). The search writes it and the
    renderer only reads it: the search is the AI's, not the simulation's, so it never goes in the
    state. Empty while the AI thinks."""

    __slots__ = ("points", "visits", "chosen")

    def __init__(self) -> None:
        self.points: list[tuple[float, float]] = []
        self.visits: list[int] = []
        self.chosen: int = NO_CHOICE

    def clear(self) -> None:
        self.points.clear()
        self.visits.clear()
        self.chosen = NO_CHOICE

    def show(self, root: Node, picked: Node, inverse: Inverse) -> None:
        """Keep the children of `root`, a search's root: where each one's throw aims, its visits,
        and which of them is `picked`. Two children may share a throw, so the one played is told
        apart by the node, not by its throw."""
        aimed = dict(zip(throws(root.table, inverse), target_points(root.table)))
        self.clear()
        for throw, child in root.children:
            if child is picked:
                self.chosen = len(self.points)
            self.points.append(aimed[throw])
            self.visits.append(child.visits)


def grow(look: LookAhead, table: Table, iterations: int, chance: random.Random) -> Generator[None, None, Node]:
    """Monte Carlo Tree Search (P10 p.12): `iterations` times, the four phases, from a root at
    `table`. Selection goes down the tree by UCB1 while every throw of a node has been tried;
    expansion tries one more throw; simulation plays the round to its end with throws at random
    (Monte Carlo, P10 p.15); and backpropagation adds the round's reward to every node on the way.
    Who throws at each node comes from the rules, as in `minimax`, and a throw that voids the round
    is not added, unless every throw of the node does. The root, with the tree under it. A
    generator, as `LookAhead.throw`."""
    seat = table.thrower
    if seat is None:
        raise ValueError("the round is over: there is no throw to choose")

    def node(at: Table) -> Node:
        """A node for `at`, with its operators to try; none once the round is over."""
        return Node(at, () if at.thrower is None else throws(at, look.inverse))

    root = node(table)
    for _ in range(iterations):
        leaf, path = root, [root]
        while not leaf.untried and leaf.children:
            parent, for_seat = leaf, leaf.table.thrower == seat
            leaf = max((child for _, child in parent.children), key=lambda child: child.ucb(parent.visits, for_seat))
            path.append(leaf)
        if leaf.untried:
            throw = leaf.untried.pop(0)
            after = yield from look.throw(leaf.table, throw)
            if voids(after) and (leaf.untried or leaf.children):
                continue
            child = node(after)
            leaf.children.append((throw, child))
            leaf = child
            path.append(leaf)
        end = leaf.table
        while end.thrower is not None:
            end = yield from look.throw(end, random_throw(end, chance, look.inverse))
        value = reward(end, seat)
        for visited in path:
            visited.visits += 1
            visited.total += value
    return root


def mcts(
    look: LookAhead, table: Table, iterations: int, chance: random.Random, targets: MctsTargets | None = None,
) -> Generator[None, None, Throw]:
    """The throw MCTS picks from `table` (`grow`): the root's child tried the most, the one the
    search trusts most, and not the one with the best mean, which may come from a lucky rollout or
    two. On a tie, the first. With no child, as when too few iterations each voided the round, the
    first of `throws`. `targets`, if given, is emptied as the search starts and filled once it picks
    from the root's children. A generator, as `LookAhead.throw`."""
    if targets is not None:
        targets.clear()
    root = yield from grow(look, table, iterations, chance)
    if not root.children:
        return throws(table, look.inverse)[0]
    throw, picked = max(root.children, key=lambda pair: pair[1].visits)
    if targets is not None:
        targets.show(root, picked, look.inverse)
    return throw


class MctsPlanner(SearchPlanner):
    """A planner for `PetanqueAI` for the easy level (P10 p.12, p.15; ADR 0051, 0066): MCTS from the
    tick's table, with the same operators and successor as MINIMAX. Its random numbers come from
    its own generator, seeded once: the same match plays the same way, and a test can repeat it.
    Each search goes to `targets`, if given, for the debug view."""

    __slots__ = ("_iterations", "_chance", "_targets")

    def __init__(
        self, iterations: int = ITERATIONS, seed: int = SEED, stones: Sequence[Stone] = STONES,
        inverse: Inverse = formula_inverse, targets: MctsTargets | None = None,
    ) -> None:
        if iterations < 1:
            raise ValueError(f"the search needs at least one iteration, got {iterations}")
        super().__init__(stones, inverse)
        self._iterations: int = iterations
        self._chance: random.Random = random.Random(seed)
        self._targets: MctsTargets | None = targets

    def plan(self, state: PetanqueState) -> Thinking:
        """The throw MCTS tries the most from the tick's state."""
        throw = yield from mcts(self._look, self._table(state), self._iterations, self._chance, self._targets)
        return release_plan(throw)
