import struct
import unittest
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS, Minigame
from party.core.state import SCORE_MAX, WON_BY, BodyValue, Header, MinigameId, Outcome, State
from party.physics.body import Body, Circle

DT: float = 1 / TICK_RATE
POINTS_TO_WIN: int = 2
BALL_RADIUS: float = 1.0
BALL_SPEED: float = 60.0  # world units per second, along x
LOB_SPEED: float = 94.0  # world units per second, upwards: with g = 980 it lands 0.19 s later, in tick 12
LOB_TICKS: int = 12
SEATS: tuple[int, ...] = tuple(range(PLAYERS))


class TallyEvent(IntFlag):
    POINT = 1


@dataclass(frozen=True, slots=True)
class TallyState(State[TallyEvent]):
    plays: int  # how many ticks the minigame has played
    ball_x: float

    MINIGAME = MinigameId.HOCKEY  # any id will do: these tests never send the state
    EVENT_BITS = TallyEvent.POINT
    BODY = struct.Struct("!If")

    def _body_values(self) -> tuple[BodyValue, ...]:
        return self.plays, self.ball_x

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        plays, ball_x = values
        return cls(header.tick, TallyEvent(header.events), header.score, header.outcome, int(plays), float(ball_x))


class Tally(Minigame[TallyState, TallyEvent]):
    """The smallest minigame that uses every operation of the base: a ball rolls on the physics,
    and a seat scores a point on the tick its player releases. `order` is the order in which the
    seats' points of one tick are counted."""

    __slots__ = ("_ball", "_plays", "_order")

    def __init__(self, points_to_win: int | None = POINTS_TO_WIN, order: tuple[int, ...] = SEATS) -> None:
        super().__init__(TallyEvent(0), points_to_win)
        self._ball: Body = Body(Circle(BALL_RADIUS), 0.0, 0.0, vx=BALL_SPEED)
        self._plays: int = 0
        self._order: tuple[int, ...] = order
        self._add_body(self._ball)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        self._plays += 1
        self._step_physics(dt)
        for seat in self._order:
            if intents[seat].released:
                self._award_point(seat)
                self._emit(TallyEvent.POINT)

    def _snapshot(self, tick: int, events: TallyEvent) -> TallyState:
        return TallyState(tick, events, self._score, self._outcome, self._plays, self._ball.x)


def _intents(*releasing: int) -> tuple[PlayerIntent, ...]:
    """One intent per seat; the seats in `releasing` release this tick."""
    return tuple(PlayerIntent(released=seat in releasing) for seat in range(PLAYERS))


class MinigameTest(unittest.TestCase):
    def test_starts_at_tick_zero_with_nobody_ahead(self) -> None:
        state = Tally().initial_state()
        self.assertEqual(
            (state.tick, state.events, state.plays, state.score, state.outcome),
            (0, TallyEvent(0), 0, (0, 0), Outcome.PLAYING),
        )

    def test_each_update_plays_one_tick(self) -> None:
        tally = Tally()
        for tick in (1, 2, 3):
            state = tally.update(tick, _intents(), DT)
            self.assertEqual((state.tick, state.plays), (tick, tick))

    def test_the_physics_moves_the_bodies_it_was_given(self) -> None:
        state = Tally().update(1, _intents(), DT)
        self.assertAlmostEqual(state.ball_x, BALL_SPEED * DT)

    def test_a_removed_body_no_longer_moves(self) -> None:
        tally = Tally()
        tally._remove_body(tally._ball)
        self.assertEqual(tally.update(1, _intents(), DT).ball_x, 0.0)

    def test_the_landings_are_the_bodies_that_reached_the_ground_in_the_last_step(self) -> None:
        tally = Tally()
        lob = Body(Circle(BALL_RADIUS), 0.0, 0.0, vz=LOB_SPEED)
        tally._add_body(lob)
        landed_on: list[int] = []
        for tick in range(1, LOB_TICKS + 2):
            tally._step_physics(DT)
            if lob in tally._landings():
                landed_on.append(tick)
        self.assertEqual(landed_on, [LOB_TICKS])

    def test_a_point_goes_to_its_seat_and_raises_the_event(self) -> None:
        state = Tally().update(1, _intents(1), DT)
        self.assertEqual(state.score, (0, 1))
        self.assertIn(TallyEvent.POINT, state.events)

    def test_events_last_one_tick(self) -> None:
        tally = Tally()
        tally.update(1, _intents(0), DT)
        self.assertEqual(tally.update(2, _intents(), DT).events, TallyEvent(0))

    def test_reaching_the_points_to_win_wins_the_match(self) -> None:
        tally = Tally()
        tally.update(1, _intents(0), DT)
        state = tally.update(2, _intents(0), DT)
        self.assertEqual((state.score, state.outcome), ((POINTS_TO_WIN, 0), WON_BY[0]))

    def test_after_the_win_nothing_is_played(self) -> None:
        tally = Tally(points_to_win=1)
        won = tally.update(1, _intents(1), DT)
        later = tally.update(2, _intents(0), DT)
        self.assertEqual(later.tick, 2)
        self.assertEqual(
            (later.plays, later.ball_x, later.score, later.outcome, later.events),
            (won.plays, won.ball_x, won.score, Outcome.SEAT_1_WON, TallyEvent(0)),
        )

    def test_two_wins_in_one_tick_go_to_the_seat_that_scored_first(self) -> None:
        cases = {(0, 1): ((1, 0), Outcome.SEAT_0_WON), (1, 0): ((0, 1), Outcome.SEAT_1_WON)}
        for order, (score, outcome) in cases.items():
            with self.subTest(order=order):
                state = Tally(points_to_win=1, order=order).update(1, _intents(0, 1), DT)
                self.assertEqual((state.score, state.outcome), (score, outcome))

    def test_points_after_the_win_do_not_count(self) -> None:
        tally = Tally(points_to_win=SCORE_MAX)
        for _ in range(SCORE_MAX + 1):
            tally._award_point(0)
        state = tally.update(1, _intents(), DT)
        self.assertEqual((state.score, state.outcome), ((SCORE_MAX, 0), WON_BY[0]))

    def test_points_to_win_must_fit_in_the_score(self) -> None:
        for points in (0, SCORE_MAX + 1):
            with self.subTest(points=points), self.assertRaises(ValueError):
                Tally(points_to_win=points)

    def test_a_point_needs_a_real_seat(self) -> None:
        tally = Tally()
        for seat in (-1, PLAYERS):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                tally._award_point(seat)

    def test_without_points_to_win_points_never_end_the_match(self) -> None:
        tally = Tally(points_to_win=None)
        for tick in range(1, SCORE_MAX + 1):
            state = tally.update(tick, _intents(0), DT)
        self.assertEqual((state.score, state.outcome), ((SCORE_MAX, 0), Outcome.PLAYING))

    def test_a_set_score_replaces_the_score_and_may_go_down(self) -> None:
        tally = Tally(points_to_win=None)
        tally._set_score(30, 20)
        tally._set_score(25, 40)
        self.assertEqual(tally.update(1, _intents(), DT).score, (25, 40))

    def test_a_set_score_must_fit_in_the_score(self) -> None:
        tally = Tally(points_to_win=None)
        for score in ((-1, 0), (0, SCORE_MAX + 1)):
            with self.subTest(score=score), self.assertRaises(ValueError):
                tally._set_score(*score)

    def test_ending_the_match_gives_it_to_the_higher_score(self) -> None:
        for score, outcome in (((30, 20), Outcome.SEAT_0_WON), ((20, 30), Outcome.SEAT_1_WON)):
            with self.subTest(score=score):
                tally = Tally(points_to_win=None)
                tally._set_score(*score)
                tally._end_match()
                self.assertEqual(tally.update(1, _intents(), DT).outcome, outcome)

    def test_ending_the_match_with_the_scores_level_is_a_draw(self) -> None:
        tally = Tally(points_to_win=None)
        tally._set_score(25, 25)
        tally._end_match()
        self.assertIs(tally.update(1, _intents(), DT).outcome, Outcome.DRAW)

    def test_after_the_end_nothing_is_played_nor_counted(self) -> None:
        tally = Tally(points_to_win=None)
        ended = tally.update(1, _intents(), DT)
        tally._end_match()
        tally._set_score(10, 0)
        tally._award_point(1)
        later = tally.update(2, _intents(0), DT)
        self.assertEqual(
            (later.plays, later.ball_x, later.score, later.outcome),
            (ended.plays, ended.ball_x, (0, 0), Outcome.DRAW),
        )

    def test_ending_a_won_match_keeps_the_win(self) -> None:
        tally = Tally(points_to_win=1)
        tally.update(1, _intents(1), DT)
        tally._end_match()
        self.assertIs(tally.update(2, _intents(), DT).outcome, Outcome.SEAT_1_WON)

    def test_one_intent_per_seat(self) -> None:
        tally = Tally()
        for count in (PLAYERS - 1, PLAYERS + 1):
            with self.subTest(count=count), self.assertRaises(ValueError):
                tally.update(1, tuple(PlayerIntent() for _ in range(count)), DT)


if __name__ == "__main__":
    unittest.main()
