import random
import unittest
from dataclasses import replace

from party.minigames.paint.codec import KEYFRAME_TICKS, MAX_PAYLOAD, REPEAT_TICKS, PaintCodec
from party.minigames.paint.simulation import PaintSimulation
from party.minigames.paint.state import CELLS, PaintState, paint_of
from party.net.remote_state import PackCodec

LOSS_SEED: int = 32  # which datagrams the lossy tests drop, the same every run


def _states(ticks: int, painted_per_tick: int = 3) -> list[PaintState]:
    """A run of states from tick 0, with a few cells painted each tick, round the floor: what the
    host would send."""
    state = PaintSimulation(5).initial_state()
    floor = bytearray(state.floor)
    states = [state]
    for tick in range(1, ticks + 1):
        for k in range(painted_per_tick):
            cell = (tick * 37 + k * 11) % CELLS
            floor[cell] = paint_of((tick + k) % 2)
        states.append(replace(state, tick=tick, floor=bytes(floor)))
    return states


class PaintCodecTest(unittest.TestCase):
    def test_states_go_and_come_back_the_same_in_order(self) -> None:
        host, guest = PaintCodec(), PaintCodec()
        for state in _states(3 * KEYFRAME_TICKS):
            with self.subTest(tick=state.tick):
                # the numbers go as float32, as in every state over the network: compare with what pack keeps
                self.assertEqual(guest.decode(host.encode(state)), PaintState.unpack(state.pack()))

    def test_the_first_state_and_every_keyframe_carry_the_whole_floor(self) -> None:
        host = PaintCodec()
        sizes = [len(host.encode(state)) for state in _states(2 * KEYFRAME_TICKS)]
        whole = sizes[0]
        self.assertEqual(sizes[KEYFRAME_TICKS], whole)
        self.assertEqual(sizes[2 * KEYFRAME_TICKS], whole)
        self.assertLess(max(sizes[1:KEYFRAME_TICKS]), whole // 2)  # the rest carry only the cells that changed

    def test_no_datagram_passes_the_payload_that_fits_one_datagram(self) -> None:
        host = PaintCodec()
        for state in _states(KEYFRAME_TICKS, painted_per_tick=40):  # far more changes than a match makes
            self.assertLessEqual(len(host.encode(state)), MAX_PAYLOAD)

    def test_a_lost_datagram_changes_nothing_the_next_ones_do_not_mend(self) -> None:
        """Every cell that changed travels in REPEAT_TICKS datagrams in a row."""
        host, guest = PaintCodec(), PaintCodec()
        chance = random.Random(LOSS_SEED)
        for state in _states(KEYFRAME_TICKS - 1):
            payload = host.encode(state)
            lost = state.tick > 0 and chance.random() < 0.3 and state.tick % REPEAT_TICKS
            if not lost:
                self.assertEqual(guest.decode(payload).floor, state.floor)

    def test_after_a_long_loss_the_next_keyframe_mends_the_floor(self) -> None:
        host, guest = PaintCodec(), PaintCodec()
        states = _states(2 * KEYFRAME_TICKS)
        for state in states:
            payload = host.encode(state)
            if 0 < state.tick < KEYFRAME_TICKS and state.tick != REPEAT_TICKS:
                continue  # a long run lost, far longer than REPEAT_TICKS; the keyframe at KEYFRAME_TICKS comes
            decoded = guest.decode(payload)
            if state.tick >= KEYFRAME_TICKS:
                self.assertEqual(decoded.floor, state.floor)

    def test_an_older_datagram_after_a_newer_one_never_takes_paint_back(self) -> None:
        host, guest = PaintCodec(), PaintCodec()
        states = _states(10)
        payloads = [host.encode(state) for state in states]
        for payload in payloads[:6]:
            guest.decode(payload)
        guest.decode(payloads[8])
        late = guest.decode(payloads[7])  # reordered: it comes after the one of tick 8
        self.assertEqual(late.tick, 7)
        self.assertEqual(guest.decode(payloads[9]).floor, states[9].floor)

    def test_a_broken_payload_is_refused(self) -> None:
        host, guest = PaintCodec(), PaintCodec()
        payload = host.encode(_states(0)[0])
        for broken in (b"", payload[:10], b"\x09" + payload[1:]):
            with self.subTest(size=len(broken)), self.assertRaises(ValueError):
                guest.decode(broken)

    def test_the_pack_codec_is_the_state_as_it_packs(self) -> None:
        state = _states(0)[0]
        codec = PackCodec(PaintState)
        self.assertEqual(codec.encode(state), state.pack())
        self.assertEqual(codec.decode(state.pack()), PaintState.unpack(state.pack()))
