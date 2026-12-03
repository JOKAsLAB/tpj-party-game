"""Petanque rules on top of the physics: what the game loop runs each tick."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS, Minigame
from party.minigames.petanque.state import (
    BALLS_PER_SEAT,
    BallState,
    JackState,
    PetanqueEvent,
    PetanqueState,
    Phase,
)
from party.minigames.petanque.stones import STONE_RESTITUTION, STONES, Stone
from party.physics.body import Body, Circle
from party.physics.gjk import gjk_point
from party.physics.world import GRAVITY, Contact, time_to_land

FIELD_WIDTH: float = 800.0  # world units, as the hockey's rink: the same window
FIELD_HEIGHT: float = 600.0
CIRCLE_X: float = FIELD_WIDTH / 2  # the throwing circle, where every ball leaves from
CIRCLE_Y: float = 540.0  # near the bottom edge, with the field ahead of it
CIRCLE_RADIUS: float = 25.0  # world units, as the renderer draws it; the rules use only its centre
BALL_RADIUS: float = 12.0
BALL_MASS: float = 1.0
JACK_RADIUS: float = 6.0
JACK_MASS: float = 0.3  # lighter than a ball: a ball that hits the jack sends it further than itself
RESTITUTION: float = 0.6  # metal balls part at a little over half the speed they met (ADR 0012)
GROUND_FRICTION: float = 300.0  # world units per second per second: soft ground, a short roll
LAUNCH_SPEED: float = 380.0  # world units per second upwards, the same for every throw
FLIGHT_SECONDS: float = time_to_land(0.0, LAUNCH_SPEED, GRAVITY)  # 0.78 s, for every throw
MIN_RANGE: float = 60.0  # world units from the circle where a tap lands: past the thrower's feet
MAX_RANGE: float = 440.0  # where a full charge lands
LANDING_KEEP: float = 0.35  # share of its speed a ball keeps when it lands: the flight decides where it ends up
AIM_SPEED: float = 1.0  # radians per second at full turn: slow, for a precise throw
STRAIGHT: float = -math.pi / 2  # straight ahead, up the screen (radians, clockwise on screen from the right)
AIM_LIMIT: float = 1.2  # radians either side of STRAIGHT: the aim never points back at the thrower
CHARGE_SECONDS: float = 1.2  # holding the charge this long reaches the full range
POINTS_TO_WIN: int = 5  # design.md
ROUND_PAUSE_TICKS: int = 3 * TICK_RATE  # how long the end of a round shows its points
FIRST_STARTER: int = 0  # the seat that throws first in the first round
TICK_SECONDS: float = 1.0 / TICK_RATE  # the step the game loop gives every tick
STONE_CLEARANCE: float = 4 * BALL_RADIUS  # room a stone leaves round the circle and the jack's spots: two balls
HIT_SPEED: float = 20.0  # world units per second two bodies part at, at least, for a touch to be a hit
# Where the jack waits, a spot a round, in turn: all of them reachable, at different distances and sides.
JACK_SPOTS: tuple[tuple[float, float], ...] = (
    (400.0, 260.0), (300.0, 200.0), (520.0, 170.0), (400.0, 320.0), (470.0, 230.0),
)


def throw_range(charge: float) -> float:
    """How far from the circle a throw lands, from MIN_RANGE for a tap (charge 0) to MAX_RANGE for a
    full charge (1), in a straight line between them."""
    return MIN_RANGE + (MAX_RANGE - MIN_RANGE) * charge


def stop_distance(charge: float) -> float:
    """How far from the circle a throw stops when nothing is in its way. It lands `throw_range(charge)`
    away, with the speed along the ground it left with, since nothing slows it in the air. It keeps
    LANDING_KEEP of that speed, v, and the ground takes GROUND_FRICTION of it every second, f, so it
    rolls v² / 2f further (P6 p.2; the formula is not in the slides). The physics moves in ticks, so
    the real roll falls short of this by about half a tick's travel."""
    reach = throw_range(charge)
    speed = LANDING_KEEP * reach / FLIGHT_SECONDS
    return reach + speed * speed / (2.0 * GROUND_FRICTION)


def landing_point(aim: float, charge: float) -> tuple[float, float]:
    """Where a throw let go now would land: its range from the circle, along the aim. The renderer
    marks it while the thrower charges."""
    reach = throw_range(charge)
    return CIRCLE_X + reach * math.cos(aim), CIRCLE_Y + reach * math.sin(aim)


def score_round(jack: JackState, balls: Sequence[BallState]) -> tuple[int | None, int]:
    """Who holds the point, and the points the round would give if it ended now. The seat with the
    ball nearest the jack holds it, and scores one point for each of its balls nearer than the
    other seat's nearest; a seat with no ball in play has none, so every ball of the holder counts.
    Nobody holds it, and the round gives nothing, with the jack off the field, with no ball in play,
    or with the two nearest balls at the same distance (ADR 0045)."""
    if not jack.in_play:
        return None, 0
    nearest = [math.inf] * PLAYERS
    for ball in balls:
        nearest[ball.seat] = min(nearest[ball.seat], math.hypot(ball.x - jack.x, ball.y - jack.y))
    first, second = nearest
    if first == second:
        return None, 0
    holder = 0 if first < second else 1
    beaten = nearest[1 - holder]
    points = sum(
        1 for ball in balls if ball.seat == holder and math.hypot(ball.x - jack.x, ball.y - jack.y) < beaten
    )
    return holder, points


def next_thrower(holder: int | None, last: int, balls_left: tuple[int, int]) -> int | None:
    """Who throws next (ADR 0045): the seat that does not hold the point, until it takes it or runs
    out of balls; with nobody holding it, `last`, the seat that threw last, again. A seat with no
    ball left passes to the other, and with none left at all the round is over (None)."""
    seat = last if holder is None else 1 - holder
    if balls_left[seat] > 0:
        return seat
    if balls_left[1 - seat] > 0:
        return 1 - seat
    return None


@dataclass(frozen=True, slots=True)
class Table:
    """A moment of a round with everything at rest: the jack, the balls, who throws now, with the
    aim it holds, the balls each seat has left, and the seat that threw first in the round, which
    starts it again if it is void. `thrower` None: the round is over. It is the
    state a search plays throws from (P10 p.9; ADR 0050): `PetanqueSimulation.set_table` puts it
    on the field, `start_throw` and `roll` play a throw with the match's own rules, and `table`
    reads the next one."""

    jack: JackState
    balls: tuple[BallState, ...]
    thrower: int | None
    aim: float
    balls_left: tuple[int, int]
    starter: int


class ThrowSource(Protocol):
    """Where a seat played from another PC gets its throws: each one the aim and the charge its
    player saw, or None while none has come (the host's lobby, ADR 0054)."""

    def take(self) -> tuple[float, float] | None: ...


_NO_INTENTS: tuple[PlayerIntent, PlayerIntent] = (PlayerIntent(), PlayerIntent())  # nobody aims while a ball moves


def _inside(x: float, y: float) -> bool:
    """Whether (x, y) is on the field, its edges included."""
    return 0.0 <= x <= FIELD_WIDTH and 0.0 <= y <= FIELD_HEIGHT


class PetanqueSimulation(Minigame[PetanqueState, PetanqueEvent]):
    """The petanque. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass Sandbox, P4
    pp.28-29). One seat throws at a time, from the circle: it turns the aim and charges, and the ball
    flies in an arc in the physics world (ballistics, ficha; ADR 0036), lands, keeps LANDING_KEEP of
    its speed and rolls, slowed by the ground and hitting the other balls and the jack with impulses
    (P6 p.2). Stones lie on the field, static convex polygons that a rolling ball or the jack hits
    and bounces off, tested with GJK (P6 p.16; ADR 0049); a ball in the air flies over them. A ball
    or the jack that leaves the field is out. Once everything has stopped, the seat
    without the point throws (`next_thrower`); after the last ball, the round gives its points
    (`score_round`) and, after a pause, the next round starts with the jack at the next spot. The
    base ends the match when a seat reaches POINTS_TO_WIN (ADR 0045). The round goes through three
    phases, a small state machine, a DFA (P5 p.8): AIMING, MOVING and ROUND_OVER. Against the AI,
    one seat may take back its last throw of the round (`_undo`, P4 p.7; ADR 0053)."""

    __slots__ = (
        "_spots", "_round", "_jack", "_jack_in", "_balls", "_thrown", "_phase", "_thrower", "_starter",
        "_aims", "_charged", "_pause", "_undo_seat", "_history", "_remote_seat", "_throws",
    )

    def __init__(
        self, jack_spots: Sequence[tuple[float, float]] = JACK_SPOTS, stones: Sequence[Stone] = STONES,
        undo_seat: int | None = None, remote_seat: int | None = None, throws: ThrowSource | None = None,
    ) -> None:
        """`jack_spots` are where the jack waits, a spot a round, in turn; each must be on the field.
        `stones` lie on the field all match, static: each must be on it, with STONE_CLEARANCE round
        the circle and every jack spot (`_place_stones`). `undo_seat` is the seat whose Undo takes
        back its last throw: the keyboard's, against the AI; None, as over the network, and Undo
        does nothing. `remote_seat` is a seat played from another PC, whose throws come whole from
        `throws`, by TCP, and not from its Release: on the host, the guest's (ADR 0054)."""
        super().__init__(PetanqueEvent(0), POINTS_TO_WIN)
        if not jack_spots:
            raise ValueError("the jack needs at least one spot")
        if not all(_inside(x, y) for x, y in jack_spots):
            raise ValueError(f"every jack spot must be on the field, got {tuple(jack_spots)}")
        self._spots: tuple[tuple[float, float], ...] = tuple(jack_spots)
        self._round: int = 0  # rounds played before this one: the jack's spot follows it
        self._jack: Body = self._make_jack()
        self._jack_in: bool = True  # the jack is on the field, and in the physics world
        self._balls: list[tuple[int, Body]] = []  # the balls in play and their seats, in the order thrown
        self._thrown: list[int] = [0] * PLAYERS  # balls each seat has thrown this round, the ones out included
        self._phase: Phase = Phase.AIMING
        self._thrower: int = FIRST_STARTER  # the seat aiming, or the last one to throw
        self._starter: int = FIRST_STARTER  # the seat that throws first in this round
        self._aims: list[float] = [STRAIGHT] * PLAYERS  # each seat's aim, kept between its throws
        self._charged: float = 0.0  # seconds the thrower has held the charge, up to CHARGE_SECONDS
        self._pause: int = 0  # ticks left of the end of the round
        if undo_seat is not None and not 0 <= undo_seat < PLAYERS:
            raise ValueError(f"undo_seat must be None or in [0, {PLAYERS - 1}], got {undo_seat}")
        self._undo_seat: int | None = undo_seat
        self._history: list[Table] = []  # the table before each throw of this round, oldest first
        if (remote_seat is None) != (throws is None):
            raise ValueError("a remote seat needs a source of throws, and a source of throws a seat")
        if remote_seat is not None and not 0 <= remote_seat < PLAYERS:
            raise ValueError(f"remote_seat must be None or in [0, {PLAYERS - 1}], got {remote_seat}")
        self._remote_seat: int | None = remote_seat
        self._throws: ThrowSource | None = throws
        self._add_body(self._jack)
        self._place_stones(stones)

    def table(self) -> Table:
        """The field as it is now, for a search. Read it when everything is at rest: a ball in
        flight is not a table."""
        thrower = self._thrower if self._phase is Phase.AIMING else None
        return Table(
            self._jack_state(), self._ball_states(), thrower, self._aims[self._thrower], self._balls_left(),
            self._starter,
        )

    def set_table(self, table: Table) -> None:
        """Put `table` on the field, in place of whatever is there, ready for its thrower to throw:
        the jack and the balls at rest where it says, the thrower with its aim, and the other seat
        aiming straight ahead. The score is not touched: a search reads only tables. A table with
        the round over, with more balls than are left to throw, or with a seat that does not exist,
        raises ValueError."""
        if table.thrower is None:
            raise ValueError("the round is over: there is no throw to play from this table")
        if not (0 <= table.thrower < PLAYERS and 0 <= table.starter < PLAYERS):
            raise ValueError(f"seats are 0 to {PLAYERS - 1}, got {table.thrower} and {table.starter}")
        if any(not 0 <= left <= BALLS_PER_SEAT for left in table.balls_left):
            raise ValueError(f"each seat has 0 to {BALLS_PER_SEAT} balls left, got {table.balls_left}")
        for _, body in self._balls:
            self._remove_body(body)
        self._balls.clear()
        if self._jack_in:
            self._remove_body(self._jack)
        self._jack = self._new_jack(table.jack.x, table.jack.y)
        self._jack_in = table.jack.in_play
        if self._jack_in:
            self._add_body(self._jack)
        for ball in table.balls:
            body = self._new_ball(ball.x, ball.y)
            self._balls.append((ball.seat, body))
            self._add_body(body)
        self._thrown = [BALLS_PER_SEAT - left for left in table.balls_left]
        self._thrower = table.thrower
        self._starter = table.starter
        self._aims = [STRAIGHT] * PLAYERS
        self._aims[table.thrower] = table.aim
        self._charged = 0.0
        self._phase = Phase.AIMING

    def start_throw(self, aim: float, charge: float) -> None:
        """The thrower throws now, with `aim` (kept within AIM_LIMIT, as a turn keeps it) and
        `charge`; `roll` plays the ticks after it."""
        if self._phase is not Phase.AIMING:
            raise ValueError("a throw needs a table waiting for one")
        seat = self._thrower
        self._aims[seat] = min(max(aim, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT)
        self._throw(seat, charge)

    def roll(self) -> bool:
        """One tick of a throw with nobody aiming, the same `_play` as a match, so a search sees
        what the match would do: whether something still moves. Once nothing does, `table` is the
        table after the throw. It always comes, as `_at_rest` says."""
        if self._phase is Phase.MOVING:
            self._play(_NO_INTENTS, TICK_SECONDS)
        return self._phase is Phase.MOVING

    def _place_stones(self, stones: Sequence[Stone]) -> None:
        """Each stone becomes a static body. One that would leave a corner off the field, or come
        closer than STONE_CLEARANCE to the circle or a jack spot, raises ValueError: a ball must
        always leave the circle, and reach the jack. The gap is measured with GJK (P6 p.16), the
        same test the physics uses against the stone."""
        keep_clear = ((CIRCLE_X, CIRCLE_Y), *self._spots)
        for stone in stones:
            body = Body(stone.polygon, stone.x, stone.y, restitution=STONE_RESTITUTION, is_static=True)
            if not all(_inside(stone.x + x, stone.y + y) for x, y in stone.polygon.points):
                raise ValueError(f"a stone must lie on the field, got {stone}")
            if any(gjk_point(body, stone.polygon, x, y)[0] < STONE_CLEARANCE for x, y in keep_clear):
                raise ValueError(f"a stone must keep {STONE_CLEARANCE} from the circle and the jack spots, got {stone}")
            self._add_body(body)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of the petanque: while the round waits for a throw, the thrower plays its intent
        and the other seat's does nothing; the physics moves everything; a ball that lands keeps only
        part of its speed; whatever has left the field is out; and once everything has stopped, the
        turn passes or the round ends. At the end of a round, the pause counts down to the next one."""
        remote = self._remote_throw()
        if self._phase is Phase.AIMING:
            undo_seat = self._undo_seat
            if undo_seat is not None and intents[undo_seat].undo:
                self._undo(undo_seat)
            elif remote is not None:
                self.start_throw(*remote)
            else:
                self._aim(intents[self._thrower], dt)
        contacts = self._step_physics(dt)
        if contacts:  # most ticks have none: a flag made and merged each tick slows the AI's search
            self._emit(self._hits(contacts))
        for ball in self._landings():
            ball.vx *= LANDING_KEEP
            ball.vy *= LANDING_KEEP
            self._emit(PetanqueEvent.LAND)
        self._take_out()
        if self._phase is Phase.MOVING and self._at_rest():
            self._pass_turn()
        elif self._phase is Phase.ROUND_OVER:
            self._pause -= 1
            if self._pause == 0:
                self._new_round()

    def _aim(self, intent: PlayerIntent, dt: float) -> None:
        """The thrower turns its aim, never more than AIM_LIMIT from straight ahead, and charges while
        the intent says so. A release throws with the charge held so far, and a tap with none. A tick
        neither charging nor releasing loses the charge: a pause or a lost focus sends the neutral
        intent, and the next tap must not throw with the charge from before it."""
        seat = self._thrower
        turned = self._aims[seat] + intent.turn * AIM_SPEED * dt
        self._aims[seat] = min(max(turned, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT)
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        if intent.released and seat != self._remote_seat:  # the remote seat's throws come by TCP
            if self._undo_seat is not None:
                self._history.append(self.table())
            self._throw(seat, self._charged / CHARGE_SECONDS)
            self._charged = 0.0
        elif not intent.charging:
            self._charged = 0.0

    def _throw(self, seat: int, charge: float) -> None:
        """A ball leaves the circle, up at LAUNCH_SPEED, and along the aim at the speed that lands it
        `throw_range(charge)` away: every throw flies FLIGHT_SECONDS, so the range is the speed along
        the ground times that time (ballistics, ficha)."""
        speed = throw_range(charge) / FLIGHT_SECONDS
        aim = self._aims[seat]
        ball = self._new_ball(CIRCLE_X, CIRCLE_Y)
        ball.vx, ball.vy, ball.vz = speed * math.cos(aim), speed * math.sin(aim), LAUNCH_SPEED
        self._balls.append((seat, ball))
        self._thrown[seat] += 1
        self._add_body(ball)
        self._phase = Phase.MOVING
        self._emit(PetanqueEvent.THROW)

    def _remote_throw(self) -> tuple[float, float] | None:
        """The remote seat's throw that came, if it is that seat's turn to throw: its aim and its
        charge. One that came out of turn is dropped, and taking one a tick keeps the source empty
        between turns, so a throw never waits for the next turn."""
        if self._throws is None:
            return None
        thrown = self._throws.take()
        if thrown is None or self._phase is not Phase.AIMING or self._thrower != self._remote_seat:
            return None
        aim, charge = thrown
        return aim, min(max(charge, 0.0), 1.0)

    def _undo(self, seat: int) -> None:
        """The undo of the Command pattern (P4 p.7), done by keeping the state, not by reversing
        each command: every throw of the round left the table before it in `_history`, and this
        puts back the last one that `seat` threw from, with the throws after it (the AI's answer)
        gone too. The balls, the jack, the balls left, who throws and its aim come back as they
        were; the other seat aims straight ahead. Only while waiting for a throw, and only within
        the round: a round over has given its points. With no throw of `seat` this round, nothing."""
        history = self._history
        if not any(table.thrower == seat for table in history):
            return
        while history[-1].thrower != seat:
            history.pop()
        self.set_table(history.pop())
        self._emit(PetanqueEvent.UNDO)

    def _hits(self, contacts: Sequence[Contact]) -> PetanqueEvent:
        """What hit what this tick, from the physics contacts, as the hockey's `_puck_hits`: the
        static bodies are the stones, and the only other moving bodies are the balls and the jack.
        The contacts come already resolved, so the speed their bodies part at along the normal is
        the hit's: a ball leaning on another parts at 0, and only HIT_SPEED or more is a hit. A
        ball that lands half over another pushes it out as it rolls on, at its own speed: a hit too."""
        events = PetanqueEvent(0)
        jack = self._jack
        for contact in contacts:
            a, b = contact.a, contact.b
            if (b.vx - a.vx) * contact.normal_x + (b.vy - a.vy) * contact.normal_y < HIT_SPEED:
                continue
            if a.is_static or b.is_static:
                events |= PetanqueEvent.STONE_HIT
            elif a is jack or b is jack:
                events |= PetanqueEvent.JACK_HIT
            else:
                events |= PetanqueEvent.BALL_HIT
        return events

    def _take_out(self) -> None:
        """A ball or the jack on the ground whose centre has left the field is out of the round, and
        out of the physics world. A ball in the air flies over the edge and is judged where it lands
        (ADR 0036). A ball out still counts as thrown."""
        balls = self._balls
        for index in range(len(balls) - 1, -1, -1):
            body = balls[index][1]
            if not body.is_airborne and not _inside(body.x, body.y):
                self._remove_body(body)
                del balls[index]
                self._emit(PetanqueEvent.OUT)
        jack = self._jack
        if self._jack_in and not _inside(jack.x, jack.y):
            self._jack_in = False
            self._remove_body(jack)
            self._emit(PetanqueEvent.OUT)

    def _at_rest(self) -> bool:
        """Nothing flies and nothing rolls. It always comes: the ground takes speed from everything
        that rolls, every tick, down to exactly 0, and a hit never adds energy (restitution at most 1,
        ADR 0012), so a throw needs no time limit."""
        for _, body in self._balls:
            if body.is_airborne or body.vx != 0.0 or body.vy != 0.0:
                return False
        jack = self._jack
        return not self._jack_in or (jack.vx == 0.0 and jack.vy == 0.0)

    def _pass_turn(self) -> None:
        """Everything has stopped after a throw. With the jack off the field the round is void; if not,
        the seat without the point throws next (`next_thrower`), and with no ball left to throw the
        round ends with its points."""
        if not self._jack_in:
            self._end_round(None, 0)
            return
        holder, points = score_round(self._jack_state(), self._ball_states())
        seat = next_thrower(holder, self._thrower, self._balls_left())
        if seat is None:
            self._end_round(holder, points)
            return
        self._thrower = seat
        self._phase = Phase.AIMING

    def _end_round(self, holder: int | None, points: int) -> None:
        """The holder scores its points one at a time: the base ends the match on the one that reaches
        POINTS_TO_WIN and does not count the rest. The holder throws first in the next round; after a
        round with no points, the seat that started this one does again."""
        if holder is not None:
            for _ in range(points):
                self._award_point(holder)
            self._starter = holder
        self._phase = Phase.ROUND_OVER
        self._pause = ROUND_PAUSE_TICKS

    def _new_round(self) -> None:
        """The balls leave the field and the jack waits at the next spot. Both seats aim straight
        ahead again, and the starter throws."""
        for _, body in self._balls:
            self._remove_body(body)
        self._balls.clear()
        if self._jack_in:
            self._remove_body(self._jack)
        self._round += 1
        self._jack = self._make_jack()
        self._jack_in = True
        self._add_body(self._jack)
        self._thrown = [0] * PLAYERS
        self._aims = [STRAIGHT] * PLAYERS
        self._thrower = self._starter
        self._phase = Phase.AIMING
        self._history.clear()

    def _make_jack(self) -> Body:
        x, y = self._spots[self._round % len(self._spots)]
        return self._new_jack(x, y)

    @staticmethod
    def _new_jack(x: float, y: float) -> Body:
        return Body(Circle(JACK_RADIUS), x, y, mass=JACK_MASS, restitution=RESTITUTION, friction=GROUND_FRICTION)

    @staticmethod
    def _new_ball(x: float, y: float) -> Body:
        """A ball at rest on the ground at (x, y)."""
        return Body(Circle(BALL_RADIUS), x, y, mass=BALL_MASS, restitution=RESTITUTION, friction=GROUND_FRICTION)

    def _balls_left(self) -> tuple[int, int]:
        first, second = self._thrown
        return BALLS_PER_SEAT - first, BALLS_PER_SEAT - second

    def _jack_state(self) -> JackState:
        jack = self._jack
        return JackState(jack.x, jack.y, self._jack_in)

    def _ball_states(self) -> tuple[BallState, ...]:
        return tuple(BallState(seat, body.x, body.y, body.z) for seat, body in self._balls)

    def _snapshot(self, tick: int, events: PetanqueEvent) -> PetanqueState:
        """The tick's state. The aim and the charge are the thrower's; the charge is 0 once it has thrown."""
        thrower = self._thrower
        return PetanqueState(
            tick, events, self._score, self._outcome, self._phase, thrower, self._aims[thrower],
            self._charged / CHARGE_SECONDS, self._balls_left(), self._jack_state(), self._ball_states(),
        )
