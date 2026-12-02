import unittest
from dataclasses import replace

import pygame

from party.core.commands import Charge, Command, Neutral, PlayerIntent, Release
from party.core.keyboard import KeyboardController
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.minigames.petanque.ai import PetanqueAI
from party.minigames.petanque.simulation import (
    CIRCLE_X,
    CIRCLE_Y,
    TICK_SECONDS,
    PetanqueSimulation,
    Table,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, PetanqueEvent, PetanqueState, Phase

SPOT: tuple[float, float] = (CIRCLE_X + 120.0, CIRCLE_Y - 310.0)  # a stone-free spot for the jack
AHEAD: tuple[float, float] = (CIRCLE_X, CIRCLE_Y - 300.0)  # straight ahead: the simple AI charges without turning
CHARGE_TICKS: int = 30  # a throw that stops short of SPOT
ROUND_TICKS: int = 60 * 60  # far longer than any throw or round takes; past it a test fails


class Undoing:
    """A small match driven tick by tick with intents, as the keyboard and the AI would give them."""

    def __init__(self, undo_seat: int | None = 0) -> None:
        self.simulation = PetanqueSimulation(jack_spots=(SPOT,), undo_seat=undo_seat)
        self.tick = 0
        self.state: PetanqueState = self.simulation.initial_state()

    def step(self, intents: tuple[PlayerIntent, PlayerIntent]) -> PetanqueState:
        self.tick += 1
        self.state = self.simulation.update(self.tick, intents, TICK_SECONDS)
        return self.state

    def throw(self, charge_ticks: int = CHARGE_TICKS) -> PetanqueState:
        """The thrower charges `charge_ticks` and lets go; then the ticks run until it is someone's
        turn again, or the round is over."""
        seat = self.state.thrower
        for _ in range(charge_ticks):
            self.step(self._for(seat, PlayerIntent(charging=True)))
        self.step(self._for(seat, PlayerIntent(released=True)))
        for _ in range(ROUND_TICKS):
            if self.state.phase is not Phase.MOVING:
                return self.state
            self.step((PlayerIntent(), PlayerIntent()))
        raise AssertionError("the throw never came to rest")

    def undo(self, seat: int) -> PetanqueState:
        return self.step(self._for(seat, PlayerIntent(undo=True)))

    @staticmethod
    def _for(seat: int, intent: PlayerIntent) -> tuple[PlayerIntent, PlayerIntent]:
        return (intent, PlayerIntent()) if seat == 0 else (PlayerIntent(), intent)


class Idle:
    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        return []


class UndoTest(unittest.TestCase):
    def test_undo_puts_back_the_table_before_the_seats_last_throw(self) -> None:
        match = Undoing()
        before: Table = match.simulation.table()
        match.throw()
        self.assertEqual(match.state.thrower, 1)  # the point is seat 0's: the other seat throws
        state = match.undo(0)
        self.assertEqual(match.simulation.table(), before)
        self.assertIn(PetanqueEvent.UNDO, state.events)
        self.assertEqual((state.balls, state.balls_left, state.thrower), ((), (BALLS_PER_SEAT, BALLS_PER_SEAT), 0))

    def test_undo_after_the_ai_answered_takes_back_both_throws(self) -> None:
        match = Undoing()
        before = match.simulation.table()
        match.throw()
        match.throw()  # seat 1's answer
        match.undo(0)
        self.assertEqual(match.simulation.table(), before)

    def test_after_two_throws_of_its_own_undo_takes_back_only_the_last(self) -> None:
        match = Undoing()
        match.throw()
        match.throw(1)  # seat 1 taps: its ball stops far short, and seat 0 keeps the point
        self.assertEqual(match.state.thrower, 1)
        match.throw(1)
        match.throw(1)  # seat 1 has thrown its three balls; seat 0 throws its second
        self.assertEqual(match.state.thrower, 0)
        second = match.simulation.table()
        match.throw()
        match.undo(0)
        self.assertEqual(match.simulation.table(), second)

    def test_with_no_throw_of_its_own_this_round_undo_does_nothing(self) -> None:
        match = Undoing()
        before = match.simulation.table()
        state = match.undo(0)
        self.assertEqual(match.simulation.table(), before)
        self.assertNotIn(PetanqueEvent.UNDO, state.events)

    def test_undo_is_ignored_while_a_ball_moves(self) -> None:
        match = Undoing()
        for _ in range(CHARGE_TICKS):
            match.step((PlayerIntent(charging=True), PlayerIntent()))
        match.step((PlayerIntent(released=True), PlayerIntent()))
        state = match.undo(0)
        self.assertIs(state.phase, Phase.MOVING)
        self.assertEqual(len(state.balls), 1)

    def test_only_the_undo_seat_may_undo_and_with_none_nobody_may(self) -> None:
        for undo_seat, asking in ((0, 1), (None, 0)):
            with self.subTest(undo_seat=undo_seat, asking=asking):
                match = Undoing(undo_seat)
                match.throw()
                match.throw()
                after = match.simulation.table()
                match.undo(asking)
                self.assertEqual(match.simulation.table(), after)

    def test_a_round_over_cannot_be_undone(self) -> None:
        match = Undoing()
        for _ in range(2 * BALLS_PER_SEAT):
            match.throw()
        self.assertIs(match.state.phase, Phase.ROUND_OVER)
        for _ in range(ROUND_TICKS):
            if match.state.phase is Phase.AIMING:
                break
            match.step((PlayerIntent(), PlayerIntent()))
        before = match.simulation.table()
        state = match.undo(0)
        self.assertEqual(match.simulation.table(), before)
        self.assertNotIn(PetanqueEvent.UNDO, state.events)

    def test_an_undo_seat_that_does_not_exist_is_refused(self) -> None:
        for seat in (-1, 2):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                PetanqueSimulation(undo_seat=seat)


class KeyboardUndoTest(unittest.TestCase):
    def test_u_on_the_keyboard_takes_back_the_players_throw(self) -> None:
        keyboard = KeyboardController()
        loop = GameLoop(PetanqueSimulation(jack_spots=(SPOT,), undo_seat=0), (keyboard, Idle()), FixedStep())
        keyboard.press(pygame.K_SPACE)
        for _ in range(CHARGE_TICKS):
            loop.advance(TICK_NS)
        keyboard.release(pygame.K_SPACE)
        for _ in range(ROUND_TICKS):
            loop.advance(TICK_NS)
            if loop.current.phase is Phase.AIMING:
                break
        self.assertEqual(len(loop.current.balls), 1)
        keyboard.press(pygame.K_u)
        loop.advance(TICK_NS)
        self.assertEqual(loop.current.balls, ())
        self.assertEqual(loop.current.thrower, 0)


class AiAfterUndoTest(unittest.TestCase):
    def _charging(self, ai: PetanqueAI, its_turn: PetanqueState) -> int:
        """Poll `ai` on its turn until it starts to charge; the tick it did."""
        for tick in range(1, ROUND_TICKS):
            if any(isinstance(command, Charge) for command in ai.poll(tick, its_turn)):
                return tick
        raise AssertionError("the AI never charged")

    def test_the_ai_lets_go_when_its_turn_goes_mid_throw(self) -> None:
        ai = PetanqueAI(1)
        aiming = PetanqueSimulation(jack_spots=(AHEAD,)).initial_state()
        tick = self._charging(ai, replace(aiming, thrower=1)) + 1
        self.assertEqual(list(ai.poll(tick, aiming)), [Neutral(tick)])  # the player undid: seat 0 throws
        self.assertEqual(list(ai.poll(tick + 1, aiming)), [])

    def test_nothing_more_is_sent_when_its_turn_ends_with_its_throw(self) -> None:
        ai = PetanqueAI(1)
        its_turn = replace(PetanqueSimulation(jack_spots=(AHEAD,)).initial_state(), thrower=1)
        tick = self._charging(ai, its_turn) + 1
        self.assertEqual(list(ai.poll(tick, replace(its_turn, charge=1.0))), [Release(tick)])
        self.assertEqual(list(ai.poll(tick + 1, replace(its_turn, phase=Phase.MOVING))), [])


if __name__ == "__main__":
    unittest.main()
