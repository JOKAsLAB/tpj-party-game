import random
import struct
import unittest
from collections.abc import Iterable

from party.core.interpolation import lerp
from party.core.loop import TICK_RATE
from party.core.state import Outcome
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState
from party.net.match import MATCH_HEADER, match_header
from party.net.remote_state import (
    CHECK_SAMPLES,
    JUMP_LAG_TICKS,
    MAX_READ_PER_TICK,
    OPENING_TICKS,
    PLAYOUT_DELAY_TICKS,
    RemoteStates,
    StateSender,
)

MATCH: int = 7

# The bad network, seeded so every run sees the same losses, repeats and delays.
SEED: int = 20
NETWORK_TICKS: int = 18_000  # five minutes of play
LOSS: float = 0.05  # one datagram in twenty never arrives; the hotspot lost 0 to 2% (ADR 0007)
REPEAT: float = 0.01  # one in a hundred of those sent comes twice
SHORT_DELAYS: tuple[int, ...] = (0, 0, 0, 1, 2, 3)  # half arrive late, so they swap places; 3 ticks is too late
VERY_LATE: float = 0.002  # one copy in five hundred is held back by the network...
VERY_LATE_TICKS: tuple[int, int] = (10, 30)  # ...for 10 to 30 ticks, up to half a second
FIRST_ON_TIME: int = 1  # the first state comes on time: it starts the drawing, 3 ticks behind, and the next frame moves it

# This PC's own trouble, on a perfect network.
SLOW_FRAME: float = 0.01  # one frame in a hundred is slow, and its ticks run with the next frame's
DRIFT_EVERY: int = 1000  # this PC's clock gains or loses a tick every 1000 ticks


def _state(tick: int, events: HockeyEvent = HockeyEvent(0)) -> HockeyState:
    """The only place that builds a state, so a change to HockeyState's fields (#14) is made once.
    The puck's x is the tick, so the drawn x says which moment of the match is on screen."""
    paddle = PaddleState(0.0, 0.0)
    return HockeyState(
        tick, events, (0, 0), Outcome.PLAYING, PuckState(float(tick), 0.0, 0.0, 0.0), (paddle, paddle)
    )


def _guest() -> RemoteStates[HockeyState]:
    return RemoteStates(HockeyState, MATCH)


def _send(guest: RemoteStates[HockeyState], ticks: Iterable[int], match: int = MATCH) -> None:
    sender = StateSender(match)
    for tick in ticks:
        guest.receive(sender.datagram(_state(tick)))


def _run(guest: RemoteStates[HockeyState], ticks: range, lost: Iterable[int] = ()) -> list[int]:
    """One host tick per guest tick, each in a frame of its own: each state is sent and taken in its
    own tick, except the lost ones. Returns the ticks the playout passed."""
    missing = set(lost)
    passed: list[int] = []
    for tick in ticks:
        if tick not in missing:
            _send(guest, [tick])
        guest.begin_frame()
        passed.extend(state.tick for state in guest.advance())
    return passed


def _drawn_x(guest: RemoteStates[HockeyState], alpha: float) -> float:
    frame = guest.frame(alpha)
    if frame is None:
        raise AssertionError("nothing to draw")
    previous, current, between = frame
    return lerp(previous.puck.x, current.puck.x, between)


def _frame_ticks(guest: RemoteStates[HockeyState], alpha: float) -> tuple[int, int, float]:
    """The ticks of the two states to draw between, and where between them."""
    frame = guest.frame(alpha)
    if frame is None:
        raise AssertionError("nothing to draw")
    previous, current, between = frame
    return previous.tick, current.tick, between


class StateSenderTest(unittest.TestCase):
    def test_a_datagram_is_the_match_number_then_the_packed_state(self) -> None:
        state = _state(42, HockeyEvent.GOAL)
        datagram = StateSender(MATCH).datagram(state)
        self.assertEqual(len(datagram), MATCH_HEADER.size + HockeyState.packed_size())
        self.assertTrue(datagram.startswith(match_header(MATCH)))
        self.assertEqual(HockeyState.unpack(datagram[MATCH_HEADER.size:]), state)

    def test_a_match_number_that_does_not_fit_a_byte_is_refused_on_both_sides(self) -> None:
        for number in (-1, 256):
            with self.subTest(number=number):
                with self.assertRaises(ValueError):
                    StateSender(number)
                with self.assertRaises(ValueError):
                    RemoteStates(HockeyState, number)


class PlayoutTest(unittest.TestCase):
    def test_nothing_to_draw_before_the_first_state(self) -> None:
        guest = _guest()
        self.assertEqual(list(guest.advance()), [])
        self.assertIsNone(guest.frame(0.5))

    def test_the_first_state_is_drawn_still_until_the_playout_reaches_it(self) -> None:
        guest = _guest()
        _run(guest, range(100, 100 + PLAYOUT_DELAY_TICKS))
        self.assertEqual(guest.frame(0.5), (_state(100), _state(100), 0.0))
        _run(guest, range(100 + PLAYOUT_DELAY_TICKS, 100 + PLAYOUT_DELAY_TICKS + 1))
        self.assertEqual(_drawn_x(guest, 0.5), 100.5)
        self.assertEqual(guest.holds, 0)

    def test_on_time_the_guest_draws_the_delay_behind_the_newest(self) -> None:
        guest = _guest()
        _run(guest, range(0, 30))
        for alpha in (0.0, 0.25, 0.99):
            self.assertAlmostEqual(_drawn_x(guest, alpha), 29 - PLAYOUT_DELAY_TICKS + alpha)
        self.assertEqual((guest.holds, guest.skips, guest.late), (0, 0, 0))

    def test_each_state_is_passed_once_in_tick_order(self) -> None:
        guest = _guest()
        passed = _run(guest, range(0, 30))
        self.assertEqual(passed, list(range(0, 30 - PLAYOUT_DELAY_TICKS)))

    def test_two_lost_in_a_row_cost_nothing(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        for tick in range(20, 40):
            _run(guest, range(tick, tick + 1), lost=[25, 26])
            self.assertAlmostEqual(_drawn_x(guest, 0.5), tick - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual(guest.holds, 0)

    def test_three_lost_in_a_row_hold_the_picture_for_one_tick(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        _run(guest, range(20, 23), lost=[20, 21, 22])
        self.assertEqual(guest.holds, 1)
        self.assertEqual(guest.frame(0.5), (_state(19), _state(19), 0.0))
        _run(guest, range(23, 24))
        self.assertEqual(guest.holds, 1)
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 23 - PLAYOUT_DELAY_TICKS + 0.5)  # from 19 to 23, over the gap

    def test_the_frame_gives_the_two_states_around_the_drawn_moment(self) -> None:
        guest = _guest()
        _run(guest, range(0, 30), lost=[28])
        self.assertEqual(_frame_ticks(guest, 0.5), (26, 27, 0.5))
        _run(guest, range(30, 31))
        self.assertEqual(_frame_ticks(guest, 0.5), (27, 29, 0.25))  # over the gap: a quarter of the way from 27 to 29

    def test_the_first_states_set_the_delay_from_the_newest_of_them(self) -> None:
        guest = _guest()
        _send(guest, [0, 1])
        guest.advance()
        self.assertEqual(_frame_ticks(guest, 0.5), (0, 0, 0.0))  # the oldest stays on screen until it is reached
        _run(guest, range(2, 4))
        self.assertEqual(_frame_ticks(guest, 0.5), (0, 1, 0.5))

    def test_the_first_states_in_a_slow_frame_stand_still_until_the_next_frame(self) -> None:
        guest = _guest()
        _send(guest, range(0, 5))  # the first frame was slow: it runs its 5 ticks in a row, and the first takes all
        for _ in range(5):
            guest.advance()
        self.assertEqual(_frame_ticks(guest, 0.5), (1, 2, 0.0))  # 3 behind the newest, and alpha does not move it
        _run(guest, range(5, 7))
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 6 - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual((guest.late, guest.holds, guest.waits), (0, 0, 0))

    def test_after_a_start_over_a_lost_state_does_not_add_to_the_delay(self) -> None:
        # By hand: the first state starts it over, 3 ticks behind 0, and from the next frame on the drawn moment
        # moves, a state or not. Standing still until a newer one came would keep it 4 behind, until a check,
        # whether state 1 is lost or comes 2 ticks late, in tick 3, a tick before the drawn moment reaches it.
        # 3 ticks late, in tick 4, the drawn moment is already at 1: state 1 is late, and the picture goes over
        # it as over a lost one, with no hold
        last = 9
        for comes_in, expected_late in ((None, 0), (3, 0), (4, 1)):
            with self.subTest(comes_in=comes_in):
                guest = _guest()
                for tick in range(last + 1):
                    if tick == comes_in:
                        _send(guest, [1])
                    _run(guest, range(tick, tick + 1), lost=[1])
                self.assertAlmostEqual(_drawn_x(guest, 0.0), last - PLAYOUT_DELAY_TICKS)
                self.assertEqual((guest.holds, guest.late), (0, expected_late))

    def test_a_slower_network_right_after_the_start_holds_the_picture_until_a_check(self) -> None:
        # The price of standing still only until the next frame (ADR 0027): state 0 comes on time, and the network is
        # `change` ticks slower from state 1 on. By hand, with +3: the drawn moment reaches 0 in tick 3, as on time,
        # and holds there; each state after it comes when its tick is drawn, so it is late and gives a sample 0
        # ahead, from tick 4. The 30th, in tick 33, makes it wait 3 ticks. State 31 comes 1 ahead in tick 34, and
        # the picture jumps to 30 and stands there until the wait ends: it moves one tick on per tick again from
        # tick 37, after 33 ticks (0.55 s) off that pace. With +6, the samples are 3 behind, from tick 7 to 36, the
        # wait is 6 ticks, and 39 ticks (0.65 s). In general CHECK_SAMPLES - PLAYOUT_DELAY_TICKS + 2 * change ticks,
        # up to 69 (1.15 s) with +21: with +22, the gap passes JUMP_LAG_TICKS, and it starts over. A ceiling, not
        # the exact count: a fix may make it shorter
        last = 4 * CHECK_SAMPLES - 1  # two seconds: one check mends it, and the next ones leave it
        for change, ceiling in ((3, 33), (6, 39), (21, 69)):
            with self.subTest(change=change):
                guest = _guest()
                _send(guest, [0])  # on time, in tick 0
                coming = 1  # the next state to send
                off_pace = 0  # ticks the picture did not move one tick on, once the drawn moment reached state 0
                previous = 0.0
                for tick in range(last + 1):
                    while coming <= tick - change:
                        _send(guest, [coming])
                        coming += 1
                    guest.begin_frame()
                    guest.advance()
                    drawn = _drawn_x(guest, 0.0)
                    if tick > PLAYOUT_DELAY_TICKS and round(drawn - previous) != 1:
                        off_pace += 1
                    previous = drawn
                self.assertLessEqual(guest.holds, 1)
                self.assertLessEqual(off_pace, ceiling)
                self.assertAlmostEqual(_drawn_x(guest, 0.0), last - change - PLAYOUT_DELAY_TICKS)

    def test_after_a_stall_the_late_states_are_dropped_and_the_picture_goes_on_at_once(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        _run(guest, range(20, 25), lost=range(20, 25))  # held back by the network...
        _send(guest, range(20, 25))  # ...and let go together, with the state of tick 25
        _run(guest, range(25, 26))
        self.assertEqual((guest.late, guest.holds), (3, 1))  # 20 to 22 came after their tick was drawn
        self.assertAlmostEqual(_drawn_x(guest, 0.0), 25 - PLAYOUT_DELAY_TICKS)
        self.assertEqual((guest.skips, guest.waits), (0, 0))

    def test_a_burst_of_ticks_in_one_frame_keeps_the_delay(self) -> None:
        for ticks in (2, 4, 8, 15):  # a slow frame runs its ticks in a row: 15 at most, 250 ms
            with self.subTest(ticks=ticks):
                guest = _guest()
                _run(guest, range(0, 20))
                _send(guest, range(20, 20 + ticks))  # the states that came during the slow frame
                for _ in range(ticks):
                    guest.advance()
                last = 20 + ticks - 1
                self.assertAlmostEqual(_drawn_x(guest, 0.0), last - PLAYOUT_DELAY_TICKS)
                _run(guest, range(last + 1, last + 6), lost=[last + 1, last + 2])
                self.assertEqual((guest.holds, guest.skips, guest.waits), (0, 0, 0))

    def test_a_lower_frame_rate_keeps_the_delay(self) -> None:
        # this PC draws every 2 or 3 ticks: each frame takes the states of its ticks together, then runs them.
        # By hand: the first frame sets the delay from its newest state, and its other ticks stand still until
        # the next frame; from then on, each frame's oldest state comes 3 ticks ahead
        for per_frame in (2, 3):
            with self.subTest(per_frame=per_frame):
                guest = _guest()
                ticks = (2 * CHECK_SAMPLES + 1) * per_frame
                for first in range(0, ticks, per_frame):
                    _send(guest, range(first, first + per_frame))
                    guest.begin_frame()
                    for _ in range(per_frame):
                        guest.advance()
                self.assertAlmostEqual(_drawn_x(guest, 0.0), ticks - 1 - PLAYOUT_DELAY_TICKS)
                self.assertEqual((guest.waits, guest.skips, guest.holds), (0, 0, 0))

    def test_when_this_pc_stands_still_the_picture_jumps_and_passes_no_old_state(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        sender = StateSender(MATCH)
        newest = 20 + JUMP_LAG_TICKS + 5
        for tick in range(20, newest + 1):  # they came while this PC stood still
            events = HockeyEvent.GOAL if tick == 21 else HockeyEvent(0)
            guest.receive(sender.datagram(_state(tick, events)))
        self.assertEqual(list(guest.advance()), [])  # not even the old goal: it would sound late
        self.assertEqual(guest.skips, 1)
        self.assertAlmostEqual(_drawn_x(guest, 0.5), newest - PLAYOUT_DELAY_TICKS)  # still until the next frame
        # then only the next tick's state, none from before the jump
        self.assertEqual(_run(guest, range(newest + 1, newest + 2)), [newest + 1 - PLAYOUT_DELAY_TICKS])

    def test_after_this_pc_stood_still_the_rest_of_its_burst_stands_still_until_the_next_frame(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        newest = 20 + JUMP_LAG_TICKS + 5
        _send(guest, range(20, newest + 1))  # they came while this PC stood still
        for _ in range(15):  # then its loop runs the ticks it owes in a row, 15 at most, and only the first takes states
            guest.advance()
        self.assertEqual(guest.skips, 1)
        self.assertAlmostEqual(_drawn_x(guest, 0.5), newest - PLAYOUT_DELAY_TICKS)  # not 11 ticks past the newest
        _run(guest, range(newest + 1, newest + 3))
        self.assertAlmostEqual(_drawn_x(guest, 0.5), newest + 2 - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual((guest.late, guest.holds, guest.waits), (0, 0, 0))

    def test_a_state_in_the_middle_of_a_burst_does_not_stop_the_picture(self) -> None:
        # By hand: the first tick of the burst starts it over from the newest. One more state comes before the
        # other ticks run, but they bring no time, so the drawn moment stands still until the next frame. Moving
        # on there would run it 11 ticks past the newest, and the picture would stop until a check waited
        guest = _guest()
        _run(guest, range(0, 20))
        newest = 20 + JUMP_LAG_TICKS + 5
        _send(guest, range(20, newest + 1))  # they came while this PC stood still
        guest.advance()  # the first of the 15 ticks it owes, in a row
        _send(guest, [newest + 1])  # in the middle of the burst
        for _ in range(14):
            guest.advance()
        self.assertAlmostEqual(_drawn_x(guest, 0.0), newest - PLAYOUT_DELAY_TICKS)
        _run(guest, range(newest + 2, newest + 2 + CHECK_SAMPLES))
        self.assertEqual((guest.holds, guest.late), (0, 0))

    def test_after_a_long_pause_only_the_newest_datagrams_are_read(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        for _ in range(600):  # ten seconds queued while the game was paused, broken so that reading one shows
            guest.receive(b"")
        guest.receive(b"")  # the oldest of the newest MAX_READ_PER_TICK, so it is read
        _send(guest, range(20, 20 + MAX_READ_PER_TICK - 1))
        guest.advance()
        self.assertEqual(guest.dropped, 1)  # the 600 before it were thrown away unread
        self.assertAlmostEqual(_drawn_x(guest, 0.0), 20 + MAX_READ_PER_TICK - 2 - PLAYOUT_DELAY_TICKS)

    def test_a_jump_needs_more_states_than_the_longest_frame_brings(self) -> None:
        for count, skips in ((15, 0), (16, 0), (17, 1)):  # by hand: 15 in a 250 ms frame; 17 is the first to jump
            with self.subTest(count=count):
                guest = _guest()
                _run(guest, range(0, 20))
                _send(guest, range(20, 20 + count))
                guest.advance()
                self.assertEqual(guest.skips, skips)

    def test_a_jump_in_the_middle_of_a_wait_starts_over(self) -> None:
        # By hand: on time, the first check is in tick 30. Then each state comes 2 ticks later, 31 in tick 33,
        # so the next 30 samples are all 1 tick ahead, and the check in tick 62 waits 2 ticks: one is left
        guest = _guest()
        _run(guest, range(0, 1 + CHECK_SAMPLES))
        for tick in range(1 + CHECK_SAMPLES, 3 + 2 * CHECK_SAMPLES):
            if tick >= 3 + CHECK_SAMPLES:
                _send(guest, [tick - 2])
            guest.advance()
        self.assertEqual(guest.waits, 1)
        newest = 2 * CHECK_SAMPLES + JUMP_LAG_TICKS + 5
        _send(guest, range(1 + 2 * CHECK_SAMPLES, newest + 1))  # they came while this PC stood still
        guest.advance()
        self.assertEqual(guest.skips, 1)
        _run(guest, range(newest + 1, newest + 3))
        self.assertAlmostEqual(_drawn_x(guest, 0.0), newest + 2 - PLAYOUT_DELAY_TICKS)  # no wait left over

    def test_a_start_over_starts_the_check_over(self) -> None:
        # By hand: 29 samples on time, then this PC stood still, and the jump came in the tick of the 30th. After
        # it, the network is 2 ticks faster: each state comes 5 ticks ahead, and the 30th of them skips 2.
        # With the old samples kept, the first after the jump would end their window, and nothing would skip yet
        guest = _guest()
        _run(guest, range(0, CHECK_SAMPLES))
        newest = CHECK_SAMPLES + JUMP_LAG_TICKS + 5
        _send(guest, range(CHECK_SAMPLES, newest + 1))  # they came while this PC stood still
        guest.advance()
        self.assertEqual(guest.skips, 1)
        _run(guest, range(newest + 3, newest + 3 + CHECK_SAMPLES))  # in its next frame, the state of newest + 3
        self.assertEqual(guest.skips, 2)
        self.assertAlmostEqual(_drawn_x(guest, 0.0), newest + 2 + CHECK_SAMPLES - PLAYOUT_DELAY_TICKS)

    def test_after_the_host_stood_still_the_picture_goes_on_at_once(self) -> None:
        guest = _guest()
        passed = _run(guest, range(0, 20))
        for _ in range(100):  # the host stood still, so its ticks did not move on, but this PC's did
            passed += [state.tick for state in guest.advance()]
        _send(guest, [21, 20])  # its first two after, swapped by the network: it starts over from 21
        passed += [state.tick for state in guest.advance()]
        self.assertEqual(guest.frame(0.5), (_state(19), _state(19), 0.0))  # drawn moment back at 18: 19 stays still
        passed += _run(guest, range(22, 30))
        self.assertEqual(passed, list(range(0, 20)) + list(range(21, 30 - PLAYOUT_DELAY_TICKS)))  # 19 only once
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 29 - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual((guest.skips, guest.holds, guest.late), (1, 1, 1))  # 21 is where it started over: not late

    def test_after_the_host_stood_still_it_starts_over_from_the_newest_of_its_burst(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        for _ in range(30):  # the host stood still for half a second...
            guest.advance()
        _send(guest, range(20, 35))  # ...then ran the ticks it owed in one frame, 15 at most: all of them came late
        guest.advance()
        self.assertEqual((guest.skips, guest.late), (1, 14))  # 20 to 33 are late; 34 is where it started over
        self.assertAlmostEqual(_drawn_x(guest, 0.0), 34 - PLAYOUT_DELAY_TICKS)  # by hand: from 34, the newest
        self.assertEqual(_run(guest, range(35, 38)), [34])  # 31 to 33 came too late to keep
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 37 - PLAYOUT_DELAY_TICKS + 0.5)

    def test_the_host_starts_it_over_after_standing_still_22_ticks(self) -> None:
        # By hand: after tick 19 the drawn moment is 16. Standing still S ticks, the state after 19 is due in
        # tick 20, and in the tick it comes back it is S - 3 overdue: 18 with 21, 19 with 22, past the 18 allowed
        for still, skips in ((21, 0), (22, 1)):
            with self.subTest(still=still):
                guest = _guest()
                _run(guest, range(0, 20))
                for _ in range(still):
                    guest.advance()
                _send(guest, range(20, 35))  # the ticks it ran in a row when it came back
                guest.advance()
                self.assertEqual(guest.skips, skips)

    def test_an_old_straggler_with_a_late_state_does_not_start_it_over(self) -> None:
        guest = _guest()
        _run(guest, range(0, 50), lost=[47, 48, 49])  # three lost in a row: the picture holds on 46
        _send(guest, [47, 25])  # 47 comes 3 ticks late, with a copy of 25 that the network held for 25 ticks
        guest.advance()
        self.assertEqual(guest.skips, 0)  # the host never stood still: the state after 46 is only a tick overdue
        _run(guest, range(51, 55))
        self.assertAlmostEqual(_drawn_x(guest, 0.0), 54 - PLAYOUT_DELAY_TICKS)

    def test_a_slower_network_makes_it_wait_and_a_faster_one_skip(self) -> None:
        # change: how many ticks later than before each state comes; acts: the tick whose check mends the delay.
        # By hand: a check comes every 30 ticks with a state, late ones too: in ticks 30, 60 and 90, but with +2
        # no state comes in 40 and 41, so 62 and 92, and with +5 none in 40 to 44, so 65 and 95. The first check
        # after the change still has samples from before it, 3 ahead, so only the next one acts. With -2, tick 40
        # brings 40 to 42, and the nearest of them is 3 ahead. With +5, each state comes after its tick is drawn,
        # so the picture holds from tick 42 until the wait gives the delay back.
        for change, waits, skips, holds, acts in ((2, 1, 0, 0, 92), (-2, 0, 1, 0, 90), (5, 1, 0, 1, 95)):
            with self.subTest(change=change):
                guest = _guest()
                passed = _run(guest, range(0, 40))
                coming = 40
                last = 40 + 3 * CHECK_SAMPLES - 1
                for tick in range(40, last + 1):
                    while coming <= tick - change:
                        _send(guest, [coming])
                        coming += 1
                    passed += [state.tick for state in guest.advance()]
                    if tick == acts - 1:
                        self.assertEqual((guest.waits, guest.skips), (0, 0))
                    if tick == acts:
                        self.assertEqual((guest.waits, guest.skips), (waits, skips))
                        still = _drawn_x(guest, 0.5) == _drawn_x(guest, 0.0)
                        self.assertEqual(still, waits == 1)  # while it waits, alpha does not move the picture
                self.assertEqual((guest.waits, guest.skips, guest.holds), (waits, skips, holds))
                self.assertAlmostEqual(_drawn_x(guest, 0.0), last - change - PLAYOUT_DELAY_TICKS)
                if change < PLAYOUT_DELAY_TICKS:  # none came late, so all passed, those the skip jumps too
                    self.assertEqual(passed, list(range(passed[-1] + 1)))


class OpeningTest(unittest.TestCase):
    """The holds of the first second after the first states, apart from the rest (#145)."""

    def test_a_hold_in_the_first_second_is_an_opening_hold_with_its_ticks(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        _run(guest, range(20, 24), lost=[20, 21, 22])  # the picture holds in tick 22 only, as in PlayoutTest
        self.assertEqual((guest.holds, guest.opening_holds, guest.opening_held_ticks), (1, 1, 1))

    def test_a_hold_after_the_first_second_is_not_an_opening_hold(self) -> None:
        guest = _guest()
        first_lost = OPENING_TICKS + 20
        _run(guest, range(0, first_lost))
        _run(guest, range(first_lost, first_lost + 4), lost=range(first_lost, first_lost + 3))
        self.assertEqual((guest.holds, guest.opening_holds, guest.opening_held_ticks), (1, 0, 0))

    def test_a_hold_after_the_first_second_adds_nothing_to_an_opening_hold_before_it(self) -> None:
        guest = _guest()
        later = OPENING_TICKS + 20
        _run(guest, range(0, later + 4), lost=[20, 21, 22, later, later + 1, later + 2])
        self.assertEqual((guest.holds, guest.opening_holds, guest.opening_held_ticks), (2, 1, 1))

    def test_the_first_second_is_the_first_tick_rate_ticks_from_the_first_states(self) -> None:
        # By hand: with the states of T - 2 to T lost, the picture holds in tick T alone. The first states come in
        # tick 0, so TICK_RATE - 1 is the last tick of the first second and TICK_RATE the first after it. The ticks
        # this PC ran before the first states came do not count
        for before, hold_tick, opening in ((0, TICK_RATE - 1, 1), (0, TICK_RATE, 0), (10, TICK_RATE - 1, 1)):
            with self.subTest(before=before, hold_tick=hold_tick):
                guest = _guest()
                for _ in range(before):
                    guest.begin_frame()
                    guest.advance()
                _run(guest, range(0, hold_tick - 2))
                _run(guest, range(hold_tick - 2, hold_tick + 2), lost=range(hold_tick - 2, hold_tick + 1))
                self.assertEqual((guest.holds, guest.opening_holds), (1, opening))

    def test_a_start_over_after_the_host_stood_still_does_not_open_the_first_second_again(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        for _ in range(30):  # the host stood still for half a second, inside the first second: an opening hold
            guest.advance()
        _send(guest, range(20, 35))  # then ran the ticks it owed in one frame
        guest.advance()
        self.assertEqual((guest.skips, guest.opening_holds), (1, 1))
        first_lost = 35 + 20  # 20 ticks on: the first second is over
        _run(guest, range(35, first_lost))
        _run(guest, range(first_lost, first_lost + 4), lost=range(first_lost, first_lost + 3))
        self.assertEqual((guest.holds, guest.opening_holds), (2, 1))

    def test_a_start_over_after_this_pc_stood_still_does_not_open_the_first_second_again(self) -> None:
        guest = _guest()
        _run(guest, range(0, OPENING_TICKS))
        newest = OPENING_TICKS + 60
        _send(guest, range(OPENING_TICKS, newest + 1))  # they came while this PC stood still
        guest.advance()
        self.assertEqual(guest.skips, 1)
        _run(guest, range(newest + 1, newest + 5), lost=range(newest + 1, newest + 4))
        self.assertEqual((guest.holds, guest.opening_holds), (1, 0))

    def test_a_slow_start_is_one_opening_hold_for_as_long_as_one_state_stays_on_screen(self) -> None:
        # The slow start of PlayoutTest: state 0 on time, each one after it `late_by` ticks late. By hand, with +3,
        # the frame shows state 0 twice from tick 3, when the drawn moment reaches it, to tick 33, when the check
        # waits: 31 ticks. From tick 34 the picture stands still between two states, a wait and not a hold. With
        # +21 the hold goes on past the first second, and all of it counts
        for late_by in (3, 21):
            with self.subTest(late_by=late_by):
                guest = _guest()
                _send(guest, [0])
                coming = 1  # the next state to send
                still = 0  # ticks the frame showed one state twice, once the drawn moment could have reached state 0
                for tick in range(4 * CHECK_SAMPLES):
                    while coming <= tick - late_by:
                        _send(guest, [coming])
                        coming += 1
                    guest.begin_frame()
                    guest.advance()
                    previous, current, _ = _frame_ticks(guest, 0.0)
                    if tick >= PLAYOUT_DELAY_TICKS and previous == current:
                        still += 1
                self.assertEqual(guest.opening_holds, 1)
                self.assertEqual(guest.opening_held_ticks, still)


class FilterTest(unittest.TestCase):
    def test_late_and_repeated_states_are_counted_and_not_drawn(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        drawn = _drawn_x(guest, 0.5)
        _send(guest, [10, 19])  # 10 is behind the playout; 19 is already kept
        self.assertEqual([state.tick for state in guest.advance()], [17])
        self.assertEqual(guest.late, 2)
        self.assertAlmostEqual(_drawn_x(guest, 0.5), drawn + 1)

    def test_a_state_that_comes_when_its_tick_is_drawn_is_late(self) -> None:
        guest = _guest()
        _run(guest, range(0, 23), lost=[20])  # after tick 22, the drawn moment is 19
        _send(guest, [20])  # it comes in the tick that draws 20
        self.assertEqual(list(guest.advance()), [])
        self.assertEqual(guest.late, 1)

    def test_at_the_start_a_state_older_than_the_one_on_screen_is_late(self) -> None:
        guest = _guest()
        _send(guest, [1])
        guest.advance()
        _send(guest, [0])  # came after the first one
        guest.advance()
        self.assertEqual(guest.late, 1)
        self.assertEqual(guest.frame(0.5), (_state(1), _state(1), 0.0))  # the picture does not go back to 0

    def test_states_out_of_order_are_drawn_in_tick_order(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        guest.advance()  # tick 20: its state is late
        _send(guest, [21, 20])  # tick 21: it comes after the next one
        passed = [state.tick for state in guest.advance()]
        passed += _run(guest, range(22, 24))
        self.assertEqual(passed, [18, 19, 20])
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 23 - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual((guest.late, guest.holds), (0, 0))

    def test_long_late_states_that_come_with_fresh_ones_are_late(self) -> None:
        guest = _guest()
        _run(guest, range(0, 20))
        _run(guest, range(20, 50), lost=range(20, 50))  # the network held them for half a second...
        _send(guest, range(20, 51))  # ...and let them go together, with the fresh ones
        self.assertEqual(list(guest.advance()), [])  # their events would sound too late
        self.assertEqual((guest.late, guest.skips), (28, 0))  # 20 to 47; the host did not stand still
        self.assertAlmostEqual(_drawn_x(guest, 0.0), 50 - PLAYOUT_DELAY_TICKS)

    def test_a_late_state_from_the_match_before_does_not_freeze_the_new_one(self) -> None:
        guest = _guest()
        _run(guest, range(0, 10))
        _send(guest, [5000], match=MATCH - 1)
        _run(guest, range(10, 20))
        self.assertEqual(guest.other_match, 1)
        self.assertAlmostEqual(_drawn_x(guest, 0.5), 19 - PLAYOUT_DELAY_TICKS + 0.5)
        self.assertEqual(guest.holds, 0)

    def test_datagrams_that_do_not_unpack_are_dropped_and_counted(self) -> None:
        good = StateSender(MATCH).datagram(_state(5))
        body = MATCH_HEADER.size + HockeyState.packed_size() - HockeyState.BODY.size  # the puck's x starts the body
        not_a_number = good[:body] + struct.pack("!f", float("nan")) + good[body + 4:]
        other_minigame = good[:MATCH_HEADER.size] + bytes([99]) + good[MATCH_HEADER.size + 1:]
        guest = _guest()
        for datagram in (b"", good[:MATCH_HEADER.size], good[:-1], good + b"\x00", not_a_number, other_minigame):
            guest.receive(datagram)
        guest.advance()
        self.assertEqual(guest.dropped, 6)
        self.assertIsNone(guest.frame(0.5))


class LongRunTest(unittest.TestCase):
    def test_on_a_bad_network_exactly_the_states_that_come_in_time_are_passed(self) -> None:
        """Five minutes of a bad network: losses, repeats, delays of up to half a second, and
        datagrams out of order. The drawn moment only moves forward, never extrapolates, and passes
        each state once if its first copy came before its tick was drawn, and never otherwise."""
        rng = random.Random(SEED)
        guest = _guest()
        sender = StateSender(MATCH)
        in_flight: dict[int, list[bytes]] = {}  # arrival tick: the datagrams that arrive then
        first_delay: dict[int, int] = {}  # tick: the delay of its first copy to arrive
        passed: list[int] = []
        drawn = -1.0
        for tick in range(NETWORK_TICKS):
            if tick < FIRST_ON_TIME:  # so the delay starts at exactly 3 ticks, which the count at the end takes
                in_flight.setdefault(tick, []).append(sender.datagram(_state(tick)))
                first_delay[tick] = 0
            elif rng.random() >= LOSS:
                copies = 2 if rng.random() < REPEAT else 1
                for _ in range(copies):
                    delay = rng.randint(*VERY_LATE_TICKS) if rng.random() < VERY_LATE else rng.choice(SHORT_DELAYS)
                    in_flight.setdefault(tick + delay, []).append(sender.datagram(_state(tick)))
                    first_delay[tick] = min(delay, first_delay.get(tick, delay))
            arriving = in_flight.pop(tick, [])
            rng.shuffle(arriving)
            for datagram in arriving:
                guest.receive(datagram)
            guest.begin_frame()
            passed.extend(state.tick for state in guest.advance())
            for alpha in (0.0, 0.5):
                frame = guest.frame(alpha)
                if frame is None:
                    continue
                previous, current, between = frame
                self.assertTrue(0.0 <= between < 1.0)
                now = lerp(previous.puck.x, current.puck.x, between)
                self.assertGreaterEqual(now, drawn)
                drawn = now
            self.assertLessEqual(tick - drawn, JUMP_LAG_TICKS + VERY_LATE_TICKS[1])
        self.assertEqual(passed, sorted(set(passed)))
        drawn_by_the_end = range(NETWORK_TICKS - PLAYOUT_DELAY_TICKS)
        in_time = [tick for tick in drawn_by_the_end if first_delay.get(tick, PLAYOUT_DELAY_TICKS) < PLAYOUT_DELAY_TICKS]
        self.assertEqual([tick for tick in passed if tick in drawn_by_the_end], in_time)

    def test_slow_frames_and_a_drifting_clock_keep_the_delay(self) -> None:
        """Five minutes on a perfect network, with this PC's frames sometimes slow, so their ticks run
        in a row with the next frame's, and its clock a tick fast or slow every DRIFT_EVERY ticks.
        The picture never stops, and it stays within a tick of the delay."""
        for drift in (-1, 0, 1):
            with self.subTest(drift=drift):
                rng = random.Random(SEED)
                guest = _guest()
                sender = StateSender(MATCH)
                owed = 0  # ticks this PC still has to run
                for tick in range(NETWORK_TICKS):
                    guest.receive(sender.datagram(_state(tick)))
                    owed += 1
                    if tick % DRIFT_EVERY == DRIFT_EVERY - 1:
                        owed += drift
                    if rng.random() < SLOW_FRAME:
                        continue
                    guest.begin_frame()
                    for _ in range(owed):
                        guest.advance()
                    owed = 0
                    if tick >= CHECK_SAMPLES:
                        self.assertLessEqual(abs(_drawn_x(guest, 0.0) - (tick - PLAYOUT_DELAY_TICKS)), 1)
                self.assertEqual(guest.holds, 0)
                if drift == 0:
                    self.assertEqual((guest.waits, guest.skips), (0, 0))
                else:
                    self.assertGreater(guest.waits + guest.skips, 0)


if __name__ == "__main__":
    unittest.main()
