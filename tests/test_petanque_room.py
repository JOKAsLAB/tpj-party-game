import unittest
from dataclasses import replace

from party.core.commands import Aim, Charge, Command, PlayerIntent, Release
from party.minigames.petanque.room import ThrowSender
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    CIRCLE_X,
    CIRCLE_Y,
    STRAIGHT,
    TICK_SECONDS,
    PetanqueSimulation,
    throw_range,
)
from party.minigames.petanque.state import PetanqueState, Phase
from party.net.lobby import ThrowInbox

SPOT: tuple[float, float] = (CIRCLE_X + 120.0, CIRCLE_Y - 310.0)  # a stone-free spot for the jack
GUEST: int = 1
AIM, CHARGE = STRAIGHT + 0.2, 0.5
IDLE: tuple[PlayerIntent, PlayerIntent] = (PlayerIntent(), PlayerIntent())
SETTLE_TICKS: int = 60 * 60  # far longer than a throw takes to come to rest


class Scripted:
    """A keyboard that gives, on each poll, the commands it was told for that tick."""

    def __init__(self, script: dict[int, list[Command]]) -> None:
        self.script = script

    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        return list(self.script.get(tick, []))


def _guests_turn() -> tuple[PetanqueSimulation, ThrowInbox, int]:
    """A host's petanque in which seat 0 has thrown and it is the guest's turn; the next tick."""
    inbox = ThrowInbox()
    simulation = PetanqueSimulation(jack_spots=(SPOT,), remote_seat=GUEST, throws=inbox)
    tick = 1
    for _ in range(30):
        simulation.update(tick, (PlayerIntent(charging=True), PlayerIntent()), TICK_SECONDS)
        tick += 1
    state = simulation.update(tick, (PlayerIntent(released=True), PlayerIntent()), TICK_SECONDS)
    while state.phase is Phase.MOVING:
        tick += 1
        state = simulation.update(tick, IDLE, TICK_SECONDS)
    if state.thrower != GUEST:
        raise AssertionError("the test needs the guest's turn")
    return simulation, inbox, tick + 1


class RemoteSeatTest(unittest.TestCase):
    def test_the_remote_seats_release_drops_the_charge_without_a_throw(self) -> None:
        simulation, _inbox, tick = _guests_turn()
        for _ in range(20):
            simulation.update(tick, (PlayerIntent(), PlayerIntent(charging=True)), TICK_SECONDS)
            tick += 1
        state = simulation.update(tick, (PlayerIntent(), PlayerIntent(released=True)), TICK_SECONDS)
        self.assertIs(state.phase, Phase.AIMING)
        self.assertEqual(len(state.balls), 1)
        self.assertEqual(state.charge, 0.0)

    def test_a_throw_from_the_source_leaves_with_its_aim_and_charge(self) -> None:
        simulation, inbox, tick = _guests_turn()
        inbox.put(AIM, CHARGE)
        state = simulation.update(tick, IDLE, TICK_SECONDS)
        self.assertIs(state.phase, Phase.MOVING)
        ball = state.balls[-1]
        self.assertEqual(ball.seat, GUEST)
        self.assertEqual(state.aim, AIM)
        while state.phase is Phase.MOVING and not state.balls[-1].z == 0.0:
            tick += 1
            state = simulation.update(tick, IDLE, TICK_SECONDS)
        # It lands throw_range(CHARGE) along AIM, give or take a tick of flight.
        landed = state.balls[-1]
        reach = ((landed.x - CIRCLE_X) ** 2 + (landed.y - CIRCLE_Y) ** 2) ** 0.5
        self.assertAlmostEqual(reach, throw_range(CHARGE), delta=throw_range(1.0) * TICK_SECONDS)

    def test_an_aim_past_the_limit_is_kept_within_it(self) -> None:
        simulation, inbox, tick = _guests_turn()
        inbox.put(STRAIGHT + 5.0, CHARGE)
        state = simulation.update(tick, IDLE, TICK_SECONDS)
        self.assertEqual(state.aim, STRAIGHT + AIM_LIMIT)

    def test_a_throw_out_of_turn_is_dropped_and_does_not_wait(self) -> None:
        inbox = ThrowInbox()
        simulation = PetanqueSimulation(jack_spots=(SPOT,), remote_seat=GUEST, throws=inbox)
        inbox.put(AIM, CHARGE)  # seat 0 throws first: not the guest's turn
        state = simulation.update(1, IDLE, TICK_SECONDS)
        self.assertEqual((state.phase, state.balls), (Phase.AIMING, ()))
        self.assertIsNone(inbox.take())  # gone, so it does not fire on the guest's turn

    def test_the_local_seat_still_throws_with_its_release(self) -> None:
        simulation = PetanqueSimulation(jack_spots=(SPOT,), remote_seat=GUEST, throws=ThrowInbox())
        simulation.update(1, (PlayerIntent(charging=True), PlayerIntent()), TICK_SECONDS)
        state = simulation.update(2, (PlayerIntent(released=True), PlayerIntent()), TICK_SECONDS)
        self.assertIs(state.phase, Phase.MOVING)

    def test_a_remote_seat_and_its_source_come_together(self) -> None:
        for seat, source in ((GUEST, None), (None, ThrowInbox()), (2, ThrowInbox())):
            with self.subTest(seat=seat, source=source), self.assertRaises(ValueError):
                PetanqueSimulation(remote_seat=seat, throws=source)


class ThrowSenderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sent: list[tuple[float, float]] = []
        start = PetanqueSimulation(jack_spots=(SPOT,)).initial_state()
        self.its_turn: PetanqueState = replace(start, thrower=GUEST, aim=AIM, charge=CHARGE)

    def _sender(self, script: dict[int, list[Command]]) -> ThrowSender:
        return ThrowSender(Scripted(script), lambda aim, charge: self.sent.append((aim, charge)), GUEST)

    def test_letting_go_on_its_turn_sends_the_aim_and_charge_it_saw_and_passes_every_command(self) -> None:
        sender = self._sender({1: [Aim(1, 1.0), Charge(1)], 2: [Release(2)]})
        self.assertEqual(sender.poll(1, self.its_turn), [Aim(1, 1.0), Charge(1)])
        self.assertEqual(self.sent, [])
        self.assertEqual(sender.poll(2, self.its_turn), [Release(2)])
        self.assertEqual(self.sent, [(AIM, CHARGE)])

    def test_one_throw_a_turn_even_with_a_second_release(self) -> None:
        sender = self._sender({1: [Release(1)], 2: [Charge(2)], 3: [Release(3)]})
        for tick in (1, 2, 3):
            sender.poll(tick, self.its_turn)  # the drawn state still shows the turn: the ball not yet seen
        self.assertEqual(len(self.sent), 1)
        sender.poll(4, replace(self.its_turn, phase=Phase.MOVING))
        sender = self._sender({5: [Release(5)]})
        sender.poll(5, self.its_turn)  # a new turn
        self.assertEqual(len(self.sent), 2)

    def test_letting_go_out_of_its_turn_sends_nothing(self) -> None:
        sender = self._sender({1: [Release(1)], 2: [Release(2)]})
        sender.poll(1, replace(self.its_turn, thrower=0))
        sender.poll(2, replace(self.its_turn, phase=Phase.MOVING))
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
