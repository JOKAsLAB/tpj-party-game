import unittest
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from party.core.commands import Charge, Command, Move, PlayerIntent, Release
from party.core.loop import TICK_NS
from party.core.state import State
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.match import match_header
from party.net.remote_match import PEER_SILENCE_NS, GuestMatch, HostMatch
from party.net.remote_state import PLAYOUT_DELAY_TICKS, RemoteStates, StateSender
from tests.doubles import FakePort

MATCH_NUMBER: int = 41  # agreed in the lobby; the game draws the first one at random
OTHER_MATCH: int = 40  # the match before
HOST_PORT: int = 50200
GUEST_PORT: int = 50201
HOST_IP: str = "192.168.1.50"
GUEST_IP: str = "192.168.1.98"
BURST_TICKS: int = 3  # one frame three ticks long, as after a slow frame
HALF_TICK_NS: int = TICK_NS // 2  # a frame shorter than a tick, as at 120 frames per second
QUARTER_TICK_NS: int = TICK_NS // 4  # what a frame a quarter longer than a tick leaves for the next one
SLOW_FRAME_TICKS: int = 5  # a slow first frame, longer than the delay, so the drawn moment falls between two states
SHORT_MATCH_FRAMES: int = 20  # a third of a second, one tick per frame
LONG_MATCH_FRAMES: int = 90  # three seconds, two ticks per frame
PAIR_TICKS: int = 2  # ticks per frame when each side must send a pair the wire can swap
CHARGE_TICK: int = 2  # when the guest starts to charge
RELEASE_TICK: int = 10  # and lets go
LOSE_EVERY: int = 3  # one datagram in three is lost, both ways
GUEST_SEAT: int = 1  # the host plays seat 0

Script = Mapping[int, Sequence[Callable[[int], Command]]]


class _Scripted:
    """A player that does, at each of its ticks, what the test wrote down for it."""

    def __init__(self, script: Script | None = None) -> None:
        self._script: Script = {} if script is None else script

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        return [make(tick) for make in self._script.get(tick, ())]


class _Recorder:
    """The hockey, writing down what the guest's seat wanted at each tick."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()
        self.guest_moves: list[float] = []  # move_x of each tick
        self.guest_releases: int = 0  # ticks in which a charge was let go

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        self.guest_moves.append(intents[GUEST_SEAT].move_x)
        if intents[GUEST_SEAT].released:
            self.guest_releases += 1
        return self._hockey.update(tick, intents, dt)


class _Wire:
    """Carries what each port sent to the other one, once per frame, as UDP may (P8 p.11): with
    `lose_every`, one datagram in that many is lost; with `swap`, each pair left comes swapped.
    It counts both, so a test can check that its network really lost and swapped."""

    def __init__(self, host: FakePort, guest: FakePort, lose_every: int = 0, swap: bool = False) -> None:
        self._ends: tuple[tuple[FakePort, FakePort], ...] = ((host, guest), (guest, host))
        self._lose_every: int = lose_every
        self._swap: bool = swap
        self._count: int = 0
        self.lost: int = 0
        self.swapped: int = 0  # pairs

    def carry(self) -> None:
        for source, target in self._ends:
            kept: list[bytes] = []
            for datagram in source.sent:
                self._count += 1
                if self._lose_every and not self._count % self._lose_every:
                    self.lost += 1
                else:
                    kept.append(datagram)
            source.sent.clear()
            if self._swap:
                for index in range(0, len(kept) - 1, 2):
                    kept[index], kept[index + 1] = kept[index + 1], kept[index]
                    self.swapped += 1
            target.inbox.extend(kept)


def _ports() -> tuple[FakePort, FakePort]:
    """The two PCs' ports, aimed at each other as the room leaves them."""
    host, guest = FakePort(HOST_PORT), FakePort(GUEST_PORT)
    host.aim((GUEST_IP, GUEST_PORT))
    guest.aim((HOST_IP, HOST_PORT))
    return host, guest


class RemoteMatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.host_port, self.guest_port = _ports()
        self.recorder: _Recorder = _Recorder()

    def _host(self) -> HostMatch[HockeyState]:
        return HostMatch(self.recorder, _Scripted(), self.host_port, MATCH_NUMBER)

    def _guest(self, script: Script | None = None) -> GuestMatch[HockeyState]:
        return GuestMatch(_Scripted(script), HockeySimulation().initial_state(), self.guest_port, MATCH_NUMBER)

    def test_the_host_sends_each_new_state_after_the_match_number(self) -> None:
        host = self._host()
        self.assertEqual(host.advance(BURST_TICKS * TICK_NS), BURST_TICKS)
        header = match_header(MATCH_NUMBER)
        self.assertTrue(all(datagram.startswith(header) for datagram in self.host_port.sent))
        ticks = [HockeyState.unpack(datagram[len(header):]).tick for datagram in self.host_port.sent]
        self.assertEqual(ticks, [1, 2, 3])
        self.assertEqual([state.tick for state in host.frame_states], [1, 2, 3])

    def test_an_idle_guest_still_sends_the_match_number_every_tick(self) -> None:
        guest = self._guest()
        guest.advance(BURST_TICKS * TICK_NS)
        self.assertEqual(self.guest_port.sent, [match_header(MATCH_NUMBER)] * BURST_TICKS)

    def test_before_any_state_the_guest_draws_the_first_one(self) -> None:
        guest = self._guest()
        guest.advance(TICK_NS)
        initial = HockeySimulation().initial_state()
        self.assertEqual((guest.previous, guest.current, guest.alpha), (initial, initial, 0.0))
        self.assertEqual(list(guest.frame_states), [])

    def test_over_a_clean_wire_the_guest_plays_seat_1_and_draws_the_hosts_states(self) -> None:
        host, guest = self._host(), self._guest({1: (lambda tick: Move(tick, 1.0, 0.0),)})
        wire = _Wire(self.host_port, self.guest_port)
        for _ in range(SHORT_MATCH_FRAMES):
            host.advance(TICK_NS)
            guest.advance(TICK_NS)
            wire.carry()
        self.assertEqual(self.recorder.guest_moves[-1], 1.0)
        self.assertTrue(0 < guest.current.tick < host.current.tick)
        self.assertLessEqual(guest.previous.tick, guest.current.tick)
        self.assertFalse(host.peer_silent or guest.peer_silent)

    def test_over_a_clean_wire_the_guest_stays_within_the_delay_and_one_frame(self) -> None:
        host, guest = self._host(), self._guest()
        wire = _Wire(self.host_port, self.guest_port)
        lags: list[int] = []
        for _ in range(LONG_MATCH_FRAMES):
            host.advance(PAIR_TICKS * TICK_NS)
            guest.advance(PAIR_TICKS * TICK_NS)
            wire.carry()
            lags.append(host.current.tick - guest.current.tick)
        # the delay, and the frame the wire holds each datagram: the drawn moment moves on every tick, not every frame
        self.assertLessEqual(max(lags), PLAYOUT_DELAY_TICKS + PAIR_TICKS)

    def test_a_frame_shorter_than_a_tick_runs_none_and_draws_between_two_states_on_both_pcs(self) -> None:
        host, guest = self._host(), self._guest()
        wire = _Wire(self.host_port, self.guest_port)
        for _ in range(SHORT_MATCH_FRAMES):
            host.advance(TICK_NS)
            guest.advance(TICK_NS)
            wire.carry()
        self.assertTrue(guest.frame_states)  # a frame with a tick passes that tick's state
        self.assertEqual((host.advance(HALF_TICK_NS), guest.advance(HALF_TICK_NS)), (0, 0))
        self.assertAlmostEqual(host.alpha, HALF_TICK_NS / TICK_NS)
        self.assertAlmostEqual(guest.alpha, HALF_TICK_NS / TICK_NS)
        self.assertEqual(list(guest.frame_states), [])  # each state once: none again in a frame with no tick

    def test_with_losses_and_swaps_a_release_reaches_the_host_once_and_states_play_in_order(self) -> None:
        script: Script = {
            CHARGE_TICK: (lambda tick: Charge(tick),),
            RELEASE_TICK: (lambda tick: Release(tick),),
        }
        host, guest = self._host(), self._guest(script)
        wire = _Wire(self.host_port, self.guest_port, lose_every=LOSE_EVERY, swap=True)
        played: list[int] = []
        drawn: list[int] = []
        for _ in range(LONG_MATCH_FRAMES):
            host.advance(PAIR_TICKS * TICK_NS)
            guest.advance(PAIR_TICKS * TICK_NS)
            wire.carry()
            played.extend(state.tick for state in guest.frame_states)
            drawn.append(guest.current.tick)
        self.assertGreater(wire.lost, 0)
        self.assertGreater(wire.swapped, 0)
        self.assertEqual(self.recorder.guest_releases, 1)
        self.assertEqual(played, sorted(set(played)))  # each once, in order
        self.assertEqual(drawn, sorted(drawn))  # the picture never goes back
        self.assertGreater(drawn[-1], 0)
        self.assertFalse(host.peer_silent or guest.peer_silent)

    def test_what_waits_at_the_port_before_a_frame_reaches_that_frames_tick(self) -> None:
        host = self._host()
        self.host_port.inbox.append(match_header(MATCH_NUMBER) + Move(1, 1.0, 0.0).pack())
        host.advance(TICK_NS)
        self.assertEqual(self.recorder.guest_moves, [1.0])  # the guest's move of tick 1, in tick 1
        guest = self._guest()
        self.guest_port.inbox.extend(self.host_port.sent)  # the host's state of tick 1
        guest.advance(TICK_NS)
        self.assertEqual(guest.current.tick, 1)

    def test_after_its_first_states_the_guest_moves_on_in_the_next_frame_without_a_newer_one(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(PAIR_TICKS * TICK_NS)  # the host's first frame: the states of ticks 1 and 2
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(TICK_NS)  # it starts over, 3 ticks behind 2
        for _ in range(PLAYOUT_DELAY_TICKS - 1):  # nothing more comes, yet each frame moves it a tick: to 1
            guest.advance(TICK_NS)
        self.assertEqual((guest.previous.tick, guest.current.tick), (1, 2))

    def test_a_slow_first_frame_draws_the_delay_behind_the_newest_state(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(SLOW_FRAME_TICKS * TICK_NS)  # the states of ticks 1 to 5
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(SLOW_FRAME_TICKS * TICK_NS)  # the first tick starts it over, 3 behind 5; the others stand still
        self.assertEqual((guest.previous.tick, guest.current.tick, guest.alpha), (2, 3, 0.0))

    def test_alpha_moves_the_picture_from_the_frame_after_a_start_over_even_with_no_tick(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(SLOW_FRAME_TICKS * TICK_NS)  # the states of ticks 1 to 5
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(TICK_NS + QUARTER_TICK_NS)  # one tick, which starts it over at 2, and a quarter left over
        self.assertEqual((guest.previous.tick, guest.current.tick, guest.alpha), (2, 3, 0.0))  # alpha does not move it
        self.assertEqual(guest.advance(HALF_TICK_NS), 0)  # the next frame runs no tick...
        self.assertEqual((guest.previous.tick, guest.current.tick), (2, 3))
        self.assertAlmostEqual(guest.alpha, (QUARTER_TICK_NS + HALF_TICK_NS) / TICK_NS)  # ...but alpha moves it

    def test_a_late_datagram_of_the_match_before_moves_nothing(self) -> None:
        host = self._host()
        self.host_port.inbox.append(match_header(OTHER_MATCH) + Move(1, 1.0, 0.0).pack())
        host.advance(TICK_NS)
        self.assertEqual(self.recorder.guest_moves, [0.0])

    def test_silence_from_the_other_pc_means_the_connection_fell(self) -> None:
        for name, make in (("host", self._host), ("guest", self._guest)):
            with self.subTest(name):
                self.host_port.inbox.clear()
                self.guest_port.inbox.clear()
                match = make()
                match.advance(PEER_SILENCE_NS - 1)
                self.assertFalse(match.peer_silent)
                match.advance(1)
                self.assertTrue(match.peer_silent)

    def test_any_datagram_from_the_other_pc_starts_the_silence_again(self) -> None:
        for name, make, port in (("host", self._host, self.host_port), ("guest", self._guest, self.guest_port)):
            with self.subTest(name):
                match = make()
                match.advance(PEER_SILENCE_NS - 1)
                port.inbox.append(match_header(OTHER_MATCH))  # even of another match: the PC is there
                match.advance(1)
                match.advance(PEER_SILENCE_NS - 1)
                self.assertFalse(match.peer_silent)

    def test_once_fallen_the_connection_stays_fallen(self) -> None:
        host = self._host()
        host.advance(PEER_SILENCE_NS)
        self.host_port.inbox.append(match_header(MATCH_NUMBER))
        host.advance(TICK_NS)
        self.assertTrue(host.peer_silent)

    def test_the_host_has_no_playout_counters(self) -> None:
        self.assertIsNone(self._host().counters)  # it draws its own states, with nothing to play out

    def test_the_guests_counters_are_those_of_the_remote_states_it_draws(self) -> None:
        guest = self._guest()
        datagram = StateSender(MATCH_NUMBER).datagram(HockeySimulation().initial_state())
        self.guest_port.inbox.extend([datagram, datagram])  # the same state twice: the second is late
        guest.advance(TICK_NS)
        self.assertIsInstance(guest.counters, RemoteStates)
        self.assertEqual(guest.counters.late, 1)


if __name__ == "__main__":
    unittest.main()
