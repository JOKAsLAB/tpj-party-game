"""The petanque AI's search: the throws it can try, how good a table is, and MINIMAX over them."""

import math
from collections.abc import Callable, Generator, Sequence

from party.core.loop import TICK_RATE
from party.minigames.petanque.ai import Thinking, charge_for
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    AIM_SPEED,
    CHARGE_SECONDS,
    CIRCLE_X,
    CIRCLE_Y,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    STRAIGHT,
    PetanqueSimulation,
    Table,
    score_round,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, PetanqueState
from party.minigames.petanque.stones import STONES, Stone

# A step of the search, which the AI takes once a tick (THINK_STEPS): this many ticks of a throw
# looked ahead, 3.5 to 7 ms measured (tools/measure_petanque_ai). A throw takes 56 to 150 of them.
ROLL_TICKS: int = 60
MEDIUM_DEPTH: int = 1  # the AI's throws only
HARD_DEPTH: int = 2  # its throws, and the throw after each, by whichever seat the rules say throws next
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # ticks of holding that make a full charge: 72
AIM_STEP: float = AIM_SPEED / TICK_RATE  # radians a tick of turning moves the aim
# The AI lets go once the charge shown is half a tick under the one planned: the charge adds up a
# tick at a time, in floats, and a sum a hair short must not cost a tick more.
RELEASE_EARLY: float = 0.5
# Where a draw may stop, round the jack: world units along the line from the circle to the jack
# (short of it, on it, past it) and across it (left, on it, right). Nine draws.
DRAW_ALONG: tuple[float, ...] = (-25.0, 0.0, 25.0)
DRAW_ACROSS: tuple[float, ...] = (-20.0, 0.0, 20.0)
SHOOT_PAST: float = 60.0  # world units past the ball it shoots at, so it rolls into it with speed to spare
FAR: float = math.hypot(FIELD_WIDTH, FIELD_HEIGHT)  # no ball is farther than this from the jack

type Throw = tuple[float, int]  # an aim, in radians, and a charge, in ticks of holding
type Inverse = Callable[[float, float], tuple[float, float]]  # a point → the aim and charge that stop a ball there


def formula_inverse(x: float, y: float) -> tuple[float, float]:
    """The aim and the charge that stop a ball at (x, y), worked out: the aim along the line from
    the circle, the short way round from STRAIGHT, and the charge by `charge_for`, the inverse of
    the braking (P6 p.2)."""
    dx, dy = x - CIRCLE_X, y - CIRCLE_Y
    aim = STRAIGHT + (math.atan2(dy, dx) - STRAIGHT + math.pi) % math.tau - math.pi
    return aim, charge_for(math.hypot(dx, dy))


def throw_toward(aim_now: float, x: float, y: float, inverse: Inverse = formula_inverse) -> Throw:
    """The throw that stops a ball at (x, y), as near as the controls allow: `inverse` gives the
    aim and the charge, then the aim goes to a whole number of ticks of turning from `aim_now`,
    within AIM_LIMIT of STRAIGHT, and the charge to a whole number of ticks of holding, at least
    one. So the AI can play exactly the throw the search simulated."""
    wanted, charge = inverse(x, y)
    aim = aim_now + round((wanted - aim_now) / AIM_STEP) * AIM_STEP
    ticks = round(charge * CHARGE_TICKS)
    return min(max(aim, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT), min(max(ticks, 1), CHARGE_TICKS)


def throws(table: Table, inverse: Inverse = formula_inverse) -> tuple[Throw, ...]:
    """The operators (P10 p.9): the throws the thrower may try from `table`, one to each of the
    `target_points`. The search picks the points; `inverse` says how to throw to each."""
    return tuple(throw_toward(table.aim, x, y, inverse) for x, y in target_points(table))


def target_points(table: Table) -> tuple[tuple[float, float], ...]:
    """Where the thrower's throws from `table` aim to stop. Nine draws round the jack (DRAW_ALONG
    by DRAW_ACROSS), and, if the other seat has a ball in play, one shot at its ball nearest the
    jack, to stop SHOOT_PAST beyond it: on the way, it hits it. The debug view draws them."""
    jack = table.jack
    dx, dy = jack.x - CIRCLE_X, jack.y - CIRCLE_Y
    length = math.hypot(dx, dy) or 1.0  # a jack on the circle's centre: any line will do
    along_x, along_y = dx / length, dy / length
    targets = [
        (jack.x + along * along_x - across * along_y, jack.y + along * along_y + across * along_x)
        for along in DRAW_ALONG for across in DRAW_ACROSS
    ]
    theirs = [ball for ball in table.balls if ball.seat != table.thrower]
    if theirs:
        ball = min(theirs, key=lambda ball: math.hypot(ball.x - jack.x, ball.y - jack.y))
        bx, by = ball.x - CIRCLE_X, ball.y - CIRCLE_Y
        reach = math.hypot(bx, by) or 1.0
        targets.append((ball.x + SHOOT_PAST * bx / reach, ball.y + SHOOT_PAST * by / reach))
    return tuple(targets)


def last_word(table: Table, seat: int) -> int:
    """The points the round gives `seat` (minus if the other seat takes them) if every ball still to
    throw is thrown well, each one nearer the jack than all the others. The rules decide who throws
    (ADR 0045): the seat without the point, until it has no ball left. So the seats take the point
    in turn, and the one with the last ball keeps it, with 1 point and one more for each ball it
    then throws alone. With no ball left to throw, it is the round's own result (`score_round`).
    A round that starts with three balls each goes to the seat that throws second."""
    holder, points = score_round(table.jack, table.balls)
    left = list(table.balls_left)
    if holder is None:
        if table.thrower is None:
            return 0
        holder, points = table.thrower, 1  # its ball takes the point nobody holds
        left[holder] -= 1
    while left[1 - holder] > 0:
        left[1 - holder] -= 1
        holder, points = 1 - holder, 1
    value = points + left[holder]
    return value if holder == seat else -value


def evaluate(table: Table, seat: int) -> float:
    """How good `table` is for `seat` (board evaluation, P10 p.10). The points the round would give
    now are not enough: the seat without the point throws next and takes it back (ADR 0050). So
    the value is `last_word`, the round's result if every ball left is thrown well, with the jack
    knocked off the field worth a new round started by the same seat, as the rules start it
    again. Ties break on the gap between the two seats' nearest balls to the jack, worth less than
    half a point: a ball nearer, or one the other seat must beat from farther, is better."""
    if not table.jack.in_play:
        again = Table(table.jack, (), table.starter, table.aim, (BALLS_PER_SEAT, BALLS_PER_SEAT), table.starter)
        return float(last_word(again, seat))
    value = float(last_word(table, seat))
    nearest = [FAR, FAR]
    for ball in table.balls:
        mine = 0 if ball.seat == seat else 1
        nearest[mine] = min(nearest[mine], math.hypot(ball.x - table.jack.x, ball.y - table.jack.y))
    return value + (nearest[1] - nearest[0]) / (2 * FAR)


def voids(table: Table) -> bool:
    """Whether the throw that led to `table` knocked the jack off the field, which voids the round.
    The search leaves such throws out (ADR 0050): the round starts again as it was, so a seat ahead
    in `evaluate` could void it again and again, and the match would never end."""
    return not table.jack.in_play


class LookAhead:
    """The successor function (P10 p.9): the table after a throw, played by a simulation of its
    own with the match's rules, physics and stones (`PetanqueSimulation.start_throw` and `roll`).
    Built once; each throw only sets the table. `inverse` is how the AI turns a point into a
    throw: the formula, or the neural network (ADR 0052). `throws` and `ticks` count the throws
    and the ticks it has played: the cost of a search (P10 p.9)."""

    __slots__ = ("_simulation", "inverse", "throws", "ticks")

    def __init__(self, stones: Sequence[Stone] = STONES, inverse: Inverse = formula_inverse) -> None:
        self._simulation: PetanqueSimulation = PetanqueSimulation(stones=stones)
        self.inverse: Inverse = inverse
        self.throws: int = 0
        self.ticks: int = 0

    def throw(self, table: Table, throw: Throw) -> Generator[None, None, Table]:
        """The table after `throw` from `table`. A generator: it yields every ROLL_TICKS ticks it
        plays, counted across throws, so a step of the search is never longer than that."""
        aim, ticks = throw
        self.throws += 1
        simulation = self._simulation
        simulation.set_table(table)
        simulation.start_throw(aim, ticks / CHARGE_TICKS)
        while simulation.roll():
            self.ticks += 1
            if self.ticks % ROLL_TICKS == 0:
                yield
        return simulation.table()


def minimax(look: LookAhead, table: Table, seat: int, depth: int) -> Generator[None, None, float]:
    """MINIMAX (P10 p.11): the value of `table` for `seat`, looking `depth` throws ahead. A leaf,
    at depth 0 or with the round over, is worth `evaluate`; otherwise the best of the throws for
    `seat` (the MAX nodes) and the worst for the other seat (the MIN nodes). Who throws comes from
    the rules (`next_thrower`, inside the simulation), not by turns: the seat without the point
    throws again. A throw that knocks the jack off the field is left out (`voids`), unless they all
    do. A generator, as `LookAhead.throw`."""
    if depth == 0 or table.thrower is None:
        return evaluate(table, seat)
    values: list[float] = []
    after = table
    for throw in throws(table, look.inverse):
        after = yield from look.throw(table, throw)
        if not voids(after):
            values.append((yield from minimax(look, after, seat, depth - 1)))
    if not values:  # every throw voids the round
        return evaluate(after, seat)
    return max(values) if table.thrower == seat else min(values)


def best_throw(look: LookAhead, table: Table, depth: int) -> Generator[None, None, Throw]:
    """The thrower's throw from `table` with the highest MINIMAX value, looking `depth` throws
    ahead; on a tie, the first of `throws`. A throw that voids the round is left out, as in
    `minimax`; if they all do, the first. A generator, as `LookAhead.throw`."""
    seat = table.thrower
    if seat is None:
        raise ValueError("the round is over: there is no throw to choose")
    options = throws(table, look.inverse)
    best, best_value = options[0], -math.inf
    for throw in options:
        after = yield from look.throw(table, throw)
        if voids(after):
            continue
        value = yield from minimax(look, after, seat, depth - 1)
        if value > best_value:
            best, best_value = throw, value
    return best


def release_plan(throw: Throw) -> tuple[float, float]:
    """The plan `PetanqueAI` plays for `throw`: its aim, and the charge at which to let go,
    RELEASE_EARLY ticks under the one planned."""
    aim, ticks = throw
    return aim, (ticks - RELEASE_EARLY) / CHARGE_TICKS


class SearchPlanner:
    """What the planners that search share: the `LookAhead`, its cost, and the table they search
    from. The state does not say who started the round, so a planner works it out on its own first
    throw of each: if the other seat has thrown, the other seat started."""

    __slots__ = ("_look", "_starter")

    def __init__(self, stones: Sequence[Stone] = STONES, inverse: Inverse = formula_inverse) -> None:
        self._look: LookAhead = LookAhead(stones, inverse)
        self._starter: int = 0  # the seat that threw first in this round, worked out on its first throw of it

    @property
    def starter(self) -> int:
        """The seat it worked out threw first in this round."""
        return self._starter

    @property
    def cost(self) -> int:
        """The throws it has looked ahead so far, in all its plans."""
        return self._look.throws

    def _table(self, state: PetanqueState) -> Table:
        """The table to search from, for the thrower of a state waiting for a throw."""
        seat = state.thrower
        if state.balls_left[seat] == BALLS_PER_SEAT:
            self._starter = seat if state.balls_left[1 - seat] == BALLS_PER_SEAT else 1 - seat
        return Table(state.jack, state.balls, seat, state.aim, state.balls_left, self._starter)


class MinimaxPlanner(SearchPlanner):
    """A planner for `PetanqueAI` that searches (P10 pp.9-11; ADR 0050): the agent's state is the
    `Table`, its operators the `throws`, its successor function the `LookAhead`, and the cost is
    the throws simulated. `depth` is the level: MEDIUM_DEPTH or HARD_DEPTH. Each step is
    ROLL_TICKS ticks looked ahead."""

    __slots__ = ("_depth",)

    def __init__(self, depth: int, stones: Sequence[Stone] = STONES, inverse: Inverse = formula_inverse) -> None:
        if depth < 1:
            raise ValueError(f"the search must look at least one throw ahead, got depth {depth}")
        super().__init__(stones, inverse)
        self._depth: int = depth

    def plan(self, state: PetanqueState) -> Thinking:
        """The best throw from the tick's state, by MINIMAX."""
        throw = yield from best_throw(self._look, self._table(state), self._depth)
        return release_plan(throw)
