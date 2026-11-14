import unittest
from collections.abc import Sequence

from party.core.commands import Command, Move, PlayerIntent, Release
from party.core.loop import MAX_FRAME_NS, NANOSECONDS_PER_SECOND, TICK_NS, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.hockey.state import HockeyEvent, HockeyState, PaddleState, PuckState

GOAL_TICK: int = 2
DISPLAY_HZ: int = 144  # a common laptop refresh rate, faster than the tick rate


def _hockey_state(tick: int, events: HockeyEvent, puck_x: float) -> HockeyState:
    return HockeyState(
        tick, events, (0, 0), Outcome.PLAYING, PuckState(puck_x, 0.0, 0.0, 0.0),
        (PaddleState(0.0, 0.0, 0.0), PaddleState(0.0, 0.0, 0.0)),
    )


class FakeSimulation:
    """Records what each update saw; scores a goal on GOAL_TICK; the puck x is the tick."""

    def __init__(self, wrong_tick: bool = False) -> None:
        self.seen: list[tuple[int, float, bool]] = []  # tick, first player's move_x, released
        self._wrong_tick: bool = wrong_tick

    def initial_state(self) -> HockeyState:
        return _hockey_state(0, HockeyEvent(0), 0.0)

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        self.seen.append((tick, intents[0].move_x, intents[0].released))
        events = HockeyEvent.GOAL if tick == GOAL_TICK else HockeyEvent(0)
        return _hockey_state(tick + 1 if self._wrong_tick else tick, events, float(tick))


class ScriptedController:
    """Gives the commands scripted for each tick and records the state tick it was shown."""

    def __init__(self, script: dict[int, list[Command]] | None = None) -> None:
        self.polls: list[tuple[int, int]] = []  # tick asked, tick of the state shown
        self._script: dict[int, list[Command]] = script or {}

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        self.polls.append((tick, state.tick))
        return self._script.get(tick, [])


def _loop(
    simulation: FakeSimulation, *controllers: ScriptedController
) -> GameLoop[HockeyState]:
    return GameLoop(simulation, controllers or (ScriptedController(),), FixedStep())


class FixedStepTest(unittest.TestCase):
    def test_one_tick_per_frame_at_the_tick_rate(self) -> None:
        step = FixedStep()
        self.assertEqual([step.advance(TICK_NS) for _ in range(600)], [1] * 600)

    def test_fast_display_runs_zero_or_one_tick_and_loses_no_time(self) -> None:
        step = FixedStep()
        frame_ns = NANOSECONDS_PER_SECOND // DISPLAY_HZ
        frames = DISPLAY_HZ * 10
        ticks = [step.advance(frame_ns) for _ in range(frames)]
        self.assertEqual(set(ticks), {0, 1})
        self.assertEqual(sum(ticks), frames * frame_ns // TICK_NS)

    def test_slow_frame_runs_several_ticks(self) -> None:
        self.assertEqual(FixedStep().advance(3 * TICK_NS), 3)

    def test_long_frame_is_cut_short(self) -> None:
        self.assertEqual(FixedStep().advance(5 * NANOSECONDS_PER_SECOND), MAX_FRAME_NS // TICK_NS)

    def test_long_frame_on_top_of_a_remainder_runs_one_tick_more(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS - 1)
        self.assertEqual(step.advance(5 * NANOSECONDS_PER_SECOND), MAX_FRAME_NS // TICK_NS + 1)

    def test_alpha_is_the_fraction_of_a_tick_left(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS + TICK_NS // 4)
        self.assertAlmostEqual(step.alpha, 0.25, places=6)
        step.advance(TICK_NS - 1)
        self.assertTrue(0.0 <= step.alpha < 1.0)

    def test_pause_runs_nothing_and_resume_drops_the_remainder(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS // 2)
        step.pause()
        self.assertEqual(step.advance(10 * NANOSECONDS_PER_SECOND), 0)
        step.resume()
        self.assertEqual(step.alpha, 0.0)
        self.assertEqual(step.advance(TICK_NS - 1), 0)

    def test_resume_without_a_pause_keeps_the_remainder(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS // 2)
        step.resume()
        self.assertAlmostEqual(step.alpha, 0.5, places=6)

    def test_dt_is_the_tick_in_seconds(self) -> None:
        self.assertAlmostEqual(FixedStep().dt, 1 / 60, places=8)  # TICK_NS is cut to a whole ns

    def test_bad_values_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            FixedStep().advance(-1)
        with self.assertRaises(ValueError):
            FixedStep(tick_ns=0)
        with self.assertRaises(ValueError):
            FixedStep(tick_ns=TICK_NS, max_frame_ns=TICK_NS - 1)


class GameLoopTest(unittest.TestCase):
    def test_controller_is_asked_with_the_last_state(self) -> None:
        controller = ScriptedController()
        _loop(FakeSimulation(), controller).advance(3 * TICK_NS)
        self.assertEqual(controller.polls, [(1, 0), (2, 1), (3, 2)])

    def test_commands_reach_the_simulation_on_their_tick(self) -> None:
        simulation = FakeSimulation()
        controller = ScriptedController({2: [Move(2, 0.5, 0.0)]})
        _loop(simulation, controller).advance(3 * TICK_NS)
        self.assertEqual([move_x for _, move_x, _ in simulation.seen], [0.0, 0.5, 0.5])

    def test_one_tick_events_last_one_tick(self) -> None:
        simulation = FakeSimulation()
        _loop(simulation, ScriptedController({1: [Release(1)]})).advance(2 * TICK_NS)
        self.assertEqual([released for _, _, released in simulation.seen], [True, False])

    def test_previous_and_current_are_the_last_two_ticks(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS)
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))
        loop.advance(TICK_NS // 2)
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))

    def test_an_event_in_a_middle_tick_is_not_lost(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(3 * TICK_NS)
        self.assertEqual([state.tick for state in loop.frame_states], [1, 2, 3])
        self.assertTrue(any(HockeyEvent.GOAL in state.events for state in loop.frame_states))
        self.assertNotIn(HockeyEvent.GOAL, loop.current.events)
        loop.advance(0)
        self.assertEqual(len(loop.frame_states), 0)

    def test_resume_draws_from_the_current_state(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(TICK_NS + TICK_NS // 2)
        loop.pause()
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        loop.resume()
        self.assertIs(loop.previous, loop.current)
        self.assertEqual(loop.alpha, 0.0)

    def test_resume_without_a_pause_changes_nothing(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS + TICK_NS // 2)
        loop.resume()
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))
        self.assertAlmostEqual(loop.alpha, 0.5, places=6)

    def test_paused_frames_make_no_states(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS)
        loop.pause()
        loop.advance(NANOSECONDS_PER_SECOND)
        self.assertEqual(len(loop.frame_states), 0)

    def test_every_player_gets_its_own_intent(self) -> None:
        simulation = FakeSimulation()
        first = ScriptedController()
        second = ScriptedController({1: [Move(1, -1.0, 0.0)]})
        _loop(simulation, first, second).advance(TICK_NS)
        self.assertEqual(simulation.seen, [(1, 0.0, False)])
        self.assertEqual(len(second.polls), 1)

    def test_simulation_with_the_wrong_tick_is_caught(self) -> None:
        with self.assertRaises(RuntimeError):
            _loop(FakeSimulation(wrong_tick=True)).advance(TICK_NS)


if __name__ == "__main__":
    unittest.main()
