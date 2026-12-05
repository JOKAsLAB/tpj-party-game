"""A match between two PCs (ADR 0026, ADR 0031): the host runs the minigame and sends each state;
the guest sends its player's commands and draws the host's states. Both read and write the room's
UDP port once per frame, in the game loop's thread, and both read like the `GameLoop`, so the
screen that draws a match does not need to know which one it has."""

from collections.abc import Sequence
from typing import Any, Protocol

from party.core.controller import Controller
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop, Simulation
from party.core.state import State
from party.net.match import match_header
from party.net.remote_commands import CommandSender, NetworkController
from party.net.remote_state import PlayoutCounts, RemoteStates, StateCodec, StateSender

# This long with nothing from the other PC, and the connection fell: both PCs send 60 datagrams
# per second, so 3 s is 180 lost in a row (ADR 0031).
PEER_SILENCE_NS: int = 3 * NANOSECONDS_PER_SECOND
HOST_SEAT: int = 0  # the host's keyboard plays seat 0, the left paddle
GUEST_SEAT: int = 1  # the guest's player, through the network, seat 1, the right paddle


class MatchPort(Protocol):
    """What a match uses of the room's UDP port, already aimed at the other PC."""

    def send(self, datagram: bytes) -> None: ...

    def receive(self) -> Sequence[bytes]: ...


class PeerSilence:
    """How long the other PC has sent nothing. UDP has no connection to fall (P8 p.11): a PC that
    closed the game, or left the network, just stops sending, so silence is the only sign, and
    how long counts as gone is a policy decision (P8 Expanded p.43). A datagram of any match
    counts, since it says the other PC is there. Once fallen, it stays fallen: the screen has
    already said so."""

    __slots__ = ("_quiet_ns", "fell")

    def __init__(self) -> None:
        self._quiet_ns: int = 0
        self.fell: bool = False

    def update(self, heard: bool, frame_ns: int) -> None:
        """One frame, after its datagrams were read: those that came during a long frame are
        there, so the frame counts only if none came."""
        if heard:
            self._quiet_ns = 0
            return
        self._quiet_ns += frame_ns
        if self._quiet_ns >= PEER_SILENCE_NS:
            self.fell = True


class HostMatch[S: State[Any]]:
    """Host side, the authority (P8 Expanded p.30; ADR 0026): this PC runs the match in a
    `GameLoop`, with its keyboard on seat 0 and the other PC's player on seat 1, as one more
    controller (Command, P4 pp.3-7). Each frame it hands the guest's datagrams to that controller,
    runs the ticks the frame is worth, and sends each new state in a datagram of its own (ADR
    0027). It holds the loop rather than extending it (composition): the loop stays the one that
    plays against the AI. No pause: the other PC's clock does not stop (ADR 0031)."""

    __slots__ = ("_port", "_guest", "_loop", "_sender", "_silence")

    def __init__(
        self, simulation: Simulation[S], keyboard: Controller[S], port: MatchPort, match_number: int,
        codec: StateCodec[S] | None = None,
    ) -> None:
        """`codec` writes each state into its datagram; with none, the whole state goes (ADR 0048)."""
        self._port: MatchPort = port
        self._guest: NetworkController = NetworkController(match_number)
        # The controllers in seat order: HOST_SEAT first, then GUEST_SEAT.
        self._loop: GameLoop[S] = GameLoop(simulation, (keyboard, self._guest), FixedStep())
        self._sender: StateSender = StateSender(match_number, codec)
        self._silence: PeerSilence = PeerSilence()

    @property
    def previous(self) -> S:
        return self._loop.previous

    @property
    def current(self) -> S:
        return self._loop.current

    @property
    def alpha(self) -> float:
        return self._loop.alpha

    @property
    def frame_states(self) -> Sequence[S]:
        """Every state made in the last frame, oldest first, as the loop gives them."""
        return self._loop.frame_states

    @property
    def peer_silent(self) -> bool:
        """Whether the guest sent nothing for PEER_SILENCE_NS: the connection fell. It stays so."""
        return self._silence.fell

    @property
    def counters(self) -> None:
        """None: the host draws the states it makes, so it has no playout to count."""
        return None

    def advance(self, frame_ns: int) -> int:
        """Read the guest's datagrams, run the frame's ticks and send their states; returns how
        many ticks ran. The match goes on after its end, so the end reaches the guest even if some
        states are lost (ADR 0031)."""
        received = self._port.receive()
        for datagram in received:
            self._guest.receive(datagram)
        self._silence.update(bool(received), frame_ns)
        ticks = self._loop.advance(frame_ns)
        for state in self._loop.frame_states:
            self._port.send(self._sender.datagram(state))
        return ticks


class GuestMatch[S: State[Any]]:
    """Guest side, the client (P8 Expanded p.30; ADR 0026): this PC runs no minigame, proposes its
    player's commands, and draws the host's accepted result, without predicting. Its own fixed
    step gives the ticks: in each one it sends its keyboard's commands, and moves on the moment it
    draws, a few ticks behind the newest state of the host's (ADR 0027). With nothing to say, it still sends the match number
    alone, so the host can tell an idle player from a PC that is gone. Before the first state it
    draws `initial`, the minigame's tick-0 state, the same on both PCs. No pause, as on the host."""

    __slots__ = (
        "_port", "_keyboard", "_sender", "_states", "_step", "_alive", "_tick", "_previous", "_current", "_alpha",
        "_frame_states", "_silence",
    )

    def __init__(
        self, keyboard: Controller[S], initial: S, port: MatchPort, match_number: int,
        codec: StateCodec[S] | None = None,
    ) -> None:
        """`codec` reads each state from its datagram, as the host's wrote it (ADR 0048)."""
        self._port: MatchPort = port
        self._keyboard: Controller[S] = keyboard
        self._sender: CommandSender = CommandSender(match_number)
        self._states: RemoteStates[S] = RemoteStates(type(initial), match_number, codec)
        self._step: FixedStep = FixedStep()
        self._alive: bytes = match_header(match_number)  # the datagram of a tick with nothing to say
        self._tick: int = initial.tick  # this PC's last tick: its commands carry the next ones
        self._previous: S = initial
        self._current: S = initial
        self._alpha: float = 0.0
        self._frame_states: list[S] = []  # reused by every frame
        self._silence: PeerSilence = PeerSilence()

    @property
    def previous(self) -> S:
        return self._previous

    @property
    def current(self) -> S:
        return self._current

    @property
    def alpha(self) -> float:
        return self._alpha

    @property
    def frame_states(self) -> Sequence[S]:
        """The host's states the drawn moment passed in the last frame, oldest first, each once,
        for their events. The list is reused on the next frame: copy it to keep it."""
        return self._frame_states

    @property
    def peer_silent(self) -> bool:
        """Whether the host sent nothing for PEER_SILENCE_NS: the connection fell. It stays so."""
        return self._silence.fell

    @property
    def counters(self) -> PlayoutCounts:
        """The playout's counters, for the debug view: how this PC drew the host's states."""
        return self._states

    def advance(self, frame_ns: int) -> int:
        """Read the host's datagrams and tell the states a frame began, then, in each of the frame's
        ticks, send the commands and move the drawn moment on; returns how many ticks ran."""
        received = self._port.receive()
        for datagram in received:
            self._states.receive(datagram)
        self._states.begin_frame()
        self._silence.update(bool(received), frame_ns)
        ticks = self._step.advance(frame_ns)
        frame_states = self._frame_states
        frame_states.clear()
        for _ in range(ticks):
            self._tick += 1
            commands = self._keyboard.poll(self._tick, self._current)
            self._port.send(self._sender.datagram(self._tick, commands) or self._alive)
            frame_states.extend(self._states.advance())
        frame = self._states.frame(self._step.alpha)
        if frame is not None:
            self._previous, self._current, self._alpha = frame
        return ticks
