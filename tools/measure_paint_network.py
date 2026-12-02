"""The Pinta's states over the network: how big each datagram is with the whole floor in every one
and with only the cells that changed, what each side spends to write and read them, and whether
the guest's floor mends when datagrams are lost.

Run from the repository root: python -m tools.measure_paint_network
"""

import random
import statistics
import time

from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.minigames.paint.ai import PaintAI
from party.minigames.paint.codec import KEYFRAME_TICKS, MAX_UDP_PAYLOAD, PaintCodec
from party.minigames.paint.simulation import MATCH_TICKS, PaintSimulation
from party.minigames.paint.state import PaintState
from party.net.match import MATCH_HEADER
from party.net.remote_state import PackCodec, StateCodec

SEED: int = 5  # the arena of the match measured
LOSS_SEED: int = 32  # which datagrams the lossy run drops, the same every run
LOSS_SHARE: float = 0.1  # of the datagrams the lossy run drops
NS_PER_US: int = 1_000
BYTES_PER_KB: int = 1_000


def _match() -> list[PaintState]:
    """Every state of a whole match, the AI against the AI, as the host would send them."""
    loop: GameLoop[PaintState] = GameLoop(PaintSimulation(SEED), (PaintAI(0), PaintAI(1)), FixedStep())
    states = [loop.current]
    for _ in range(MATCH_TICKS - 1):
        loop.advance(TICK_NS)
        states.extend(loop.frame_states)
    return states


def _sizes(states: list[PaintState], codec: StateCodec[PaintState]) -> tuple[list[int], float]:
    """The size of each datagram, the match number included, and microseconds to write one."""
    started = time.perf_counter_ns()
    sizes = [MATCH_HEADER.size + len(codec.encode(state)) for state in states]
    return sizes, (time.perf_counter_ns() - started) / len(states) / NS_PER_US


def _read_us(states: list[PaintState]) -> float:
    """Microseconds for the guest to read one datagram of the Pinta's codec, every one arriving."""
    host, guest = PaintCodec(), PaintCodec()
    payloads = [host.encode(state) for state in states]
    started = time.perf_counter_ns()
    for payload in payloads:
        guest.decode(payload)
    return (time.perf_counter_ns() - started) / len(payloads) / NS_PER_US


def _lossy(states: list[PaintState]) -> tuple[int, int, int]:
    """With LOSS_SHARE of the datagrams lost: how many arrived, on how many of them the guest's floor
    differed from the host's, and the longest run of such ticks."""
    host, guest = PaintCodec(), PaintCodec()
    chance = random.Random(LOSS_SEED)
    arrived = wrong = run = longest = 0
    for state in states:
        payload = host.encode(state)
        if chance.random() < LOSS_SHARE:
            continue
        arrived += 1
        if guest.decode(payload).floor != state.floor:
            wrong += 1
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return arrived, wrong, longest


def _print(name: str, sizes: list[int], write_us: float) -> None:
    per_second = statistics.mean(sizes) * TICK_RATE / BYTES_PER_KB
    print(
        f"  {name:<28} min {min(sizes):5} B  mean {statistics.mean(sizes):7.1f} B  max {max(sizes):5} B  "
        f"{per_second:6.1f} kB/s  write {write_us:6.1f} us"
    )


def main() -> None:
    states = _match()
    print(f"A Pinta match, the AI against the AI, seed {SEED}: {len(states)} states, one datagram each")
    whole, whole_us = _sizes(states, PackCodec(PaintState))
    changes, changes_us = _sizes(states, PaintCodec())
    _print("the whole state every tick", whole, whole_us)
    _print("only the cells that changed", changes, changes_us)
    print(f"  keyframes every {KEYFRAME_TICKS} ticks; largest datagram {max(changes)} of {MAX_UDP_PAYLOAD} bytes")
    print(f"  the guest reads one in {_read_us(states):.1f} us")
    arrived, wrong, longest = _lossy(states)
    print(
        f"With {LOSS_SHARE:.0%} lost: {arrived} arrived; the guest's floor differed on {wrong} of them, "
        f"at most {longest} in a row"
    )


if __name__ == "__main__":
    main()
