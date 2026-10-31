"""Fixed-step game loop: the simulation advances in ticks of the same length, whatever the frame rate."""

from collections.abc import Sequence
from typing import Any, Protocol

from party.core.commands import PlayerIntent
from party.core.controller import Controller
from party.core.state import State

NANOSECONDS_PER_SECOND: int = 1_000_000_000
TICK_RATE: int = 60  # simulation ticks per second (design.md)
TICK_NS: int = NANOSECONDS_PER_SECOND // TICK_RATE
MAX_FRAME_NS: int = 250_000_000  # a longer frame (alt-tab, dragging the window) counts as this


class FixedStep:
    """Fixed timestep with an accumulator (not in the slides): real time goes in, whole ticks come
    out, and the remainder waits for the next frame. Time is counted in integer nanoseconds,
    so the sum never drifts the way a float sum does."""

    __slots__ = ("_tick_ns", "_max_frame_ns", "_accumulator_ns", "_paused")

    def __init__(self, tick_ns: int = TICK_NS, max_frame_ns: int = MAX_FRAME_NS) -> None:
        if tick_ns <= 0:
            raise ValueError(f"tick_ns must be positive, got {tick_ns}")
        if max_frame_ns < tick_ns:
            raise ValueError(f"max_frame_ns must be at least one tick, got {max_frame_ns}")
        self._tick_ns: int = tick_ns
        self._max_frame_ns: int = max_frame_ns
        self._accumulator_ns: int = 0
        self._paused: bool = False

    @property
    def dt(self) -> float:
        """Seconds per tick, the dt the physics steps with."""
        return self._tick_ns / NANOSECONDS_PER_SECOND

    @property
    def alpha(self) -> float:
        """How far real time is between the last tick and the next one, in [0, 1)."""
        return self._accumulator_ns / self._tick_ns

    @property
    def paused(self) -> bool:
        return self._paused

    def advance(self, frame_ns: int) -> int:
        """Add one frame of real time; returns how many ticks to run now."""
        if frame_ns < 0:
            raise ValueError(f"frame_ns must not be negative, got {frame_ns}")
        if self._paused:
            return 0
        self._accumulator_ns += min(frame_ns, self._max_frame_ns)
        ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
        return ticks

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        """Start again from a whole tick: time spent paused is never simulated. Without a pause
        before it, it does nothing."""
        if not self._paused:
            return
        self._paused = False
        self._accumulator_ns = 0


class Simulation[S: State[Any]](Protocol):
    """A minigame as the loop sees it (Update Method, P4 pp.25-26): the loop does not know what
    the minigame does, only that `update` simulates one tick."""

    def initial_state(self) -> S:
        """The tick-0 state, made before the first update."""
        ...

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """Simulate `tick` with each player's intent, in seat order, and return its state."""
        ...


class GameLoop[S: State[Any]]:
    """Game Loop (P4 p.24): each tick asks the controllers for commands, applies them and updates
    the simulation. The last two states are a Double Buffer (P4 p.23): readers see `previous` and
    `current`, finished and immutable, while the next one is made; the swap is a reference."""

    __slots__ = (
        "_simulation", "_controllers", "_step", "_intents", "_previous", "_current", "_frame_states",
    )

    def __init__(
        self, simulation: Simulation[S], controllers: Sequence[Controller[S]], step: FixedStep
    ) -> None:
        self._simulation: Simulation[S] = simulation
        self._controllers: tuple[Controller[S], ...] = tuple(controllers)
        self._step: FixedStep = step
        self._intents: tuple[PlayerIntent, ...] = tuple(PlayerIntent() for _ in self._controllers)
        self._current: S = simulation.initial_state()
        self._previous: S = self._current
        self._frame_states: list[S] = []

    @property
    def previous(self) -> S:
        return self._previous

    @property
    def current(self) -> S:
        return self._current

    @property
    def alpha(self) -> float:
        """Where to draw between `previous` (0) and `current` (1)."""
        return self._step.alpha

    @property
    def paused(self) -> bool:
        return self._step.paused

    @property
    def frame_states(self) -> Sequence[S]:
        """Every state made in the last frame, oldest first, so no tick's events are missed. The
        list is reused on the next frame: copy it to keep it."""
        return self._frame_states

    def advance(self, frame_ns: int) -> int:
        """Run the ticks one frame of real time is worth; returns how many ran."""
        ticks = self._step.advance(frame_ns)
        self._frame_states.clear()
        for _ in range(ticks):
            self._run_tick()
        return ticks

    def pause(self) -> None:
        self._step.pause()

    def resume(self) -> None:
        """With the accumulator back at 0, drawing restarts at `current`, not a tick behind it.
        Without a pause before it, it does nothing."""
        if not self._step.paused:
            return
        self._step.resume()
        self._previous = self._current

    def _run_tick(self) -> None:
        tick = self._current.tick + 1
        for controller, intent in zip(self._controllers, self._intents):
            for command in controller.poll(tick, self._current):
                command.execute(intent)
        state = self._simulation.update(tick, self._intents, self._step.dt)
        if state.tick != tick:
            raise RuntimeError(f"simulation returned tick {state.tick} for tick {tick}")
        self._previous, self._current = self._current, state
        self._frame_states.append(state)
        for intent in self._intents:
            intent.clear_edges()
