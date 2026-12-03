import math
import unittest
from dataclasses import replace

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.services import Sound, services
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    AIM_SPEED,
    BALL_RADIUS,
    CHARGE_SECONDS,
    CIRCLE_X,
    CIRCLE_Y,
    JACK_RADIUS,
    MAX_RANGE,
    MIN_RANGE,
    ROUND_PAUSE_TICKS,
    STRAIGHT,
    PetanqueSimulation,
)
from party.minigames.petanque.sounds import PetanqueSounds
from party.minigames.petanque.state import CHARGE_MAX, BallState, JackState, PetanqueEvent, PetanqueState, Phase
from tests.doubles import RecordingAudio

OPENING: PetanqueState = PetanqueSimulation().initial_state()  # the first throw waits, no charge, no events
JACK_OUT: JackState = JackState(-5.0, 300.0, in_play=False)  # knocked off the field: the round is void
HELD: tuple[BallState, ...] = (BallState(0, OPENING.jack.x, OPENING.jack.y + 30.0),)  # seat 0 holds the point
DT: float = 1 / TICK_RATE
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # holding the charge this long is a full charge
HALF_TICKS: int = CHARGE_TICKS // 2  # a charge of 0.5
SHORT_OF_HALF_TICKS: int = HALF_TICKS - 2  # lands a little short of a half charge's ball and rolls into it
AHEAD: tuple[tuple[float, float], ...] = ((CIRCLE_X, CIRCLE_Y - 280.0),)  # a jack straight ahead, 280 away
AWAY: tuple[tuple[float, float], ...] = ((100.0, 100.0),)  # a jack far from the straight line, out of the way
SETTLE_TICKS: int = 10 * TICK_RATE  # far longer than any throw takes to stop
TURN_TICKS: int = math.ceil(AIM_LIMIT / (AIM_SPEED * DT)) + 1  # turning this long reaches the aim's limit


def _state(
    tick: int, events: PetanqueEvent = PetanqueEvent(0), phase: Phase = Phase.AIMING, charge: float = 0.0,
    jack: JackState = OPENING.jack, balls: tuple[BallState, ...] = (),
) -> PetanqueState:
    """A state of tick `tick` with `events`, in `phase`, the thrower's `charge`, the jack and the balls."""
    return replace(OPENING, tick=tick, events=events, phase=phase, charge=charge, jack=jack, balls=balls)


class PetanqueSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: PetanqueSounds = PetanqueSounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: PetanqueState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played

    def test_each_event_has_its_sound(self) -> None:
        for event, sound in (
            (PetanqueEvent.THROW, Sound.BALL_THROWN),
            (PetanqueEvent.LAND, Sound.BALL_LANDED),
            (PetanqueEvent.BALL_HIT, Sound.BALLS_CLACK),
            (PetanqueEvent.JACK_HIT, Sound.JACK_HIT),
            (PetanqueEvent.STONE_HIT, Sound.PUCK_HIT_WALL),
            (PetanqueEvent.OUT, Sound.BALL_OUT),
            (PetanqueEvent.UNDO, Sound.THROW_UNDONE),
        ):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event)), [sound])

    def test_a_fact_of_one_tick_on_ticks_in_a_row_sounds_each_time(self) -> None:
        # two balls landing on ticks in a row are two landings, as two shots of the Pinta
        self.assertEqual(self._heard(_state(1, PetanqueEvent.LAND)), [Sound.BALL_LANDED])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.LAND)), [Sound.BALL_LANDED])

    def test_a_hit_on_ticks_in_a_row_sounds_once(self) -> None:
        # balls piled up pass a hit on over several ticks: one clack, as a hockey contact
        self.assertEqual(self._heard(_state(1, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.BALL_HIT), _state(3, PetanqueEvent.BALL_HIT)), [])
        self.assertEqual(self._heard(_state(4), _state(5, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])

    def test_a_new_kind_of_hit_sounds_while_another_goes_on(self) -> None:
        self._heard(_state(1, PetanqueEvent.BALL_HIT))
        self.assertEqual(
            self._heard(_state(2, PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT)), [Sound.JACK_HIT]
        )

    def test_each_sound_plays_at_most_once_a_frame(self) -> None:
        self.assertEqual(self._heard(_state(1, PetanqueEvent.LAND), _state(2, PetanqueEvent.LAND)), [Sound.BALL_LANDED])

    def test_a_bit_on_an_older_state_of_the_frame_still_sounds(self) -> None:
        # a frame of two ticks: the bit is on the first, the second is quiet, and the frame plays it
        for event, sound in ((PetanqueEvent.LAND, Sound.BALL_LANDED), (PetanqueEvent.BALL_HIT, Sound.BALLS_CLACK)):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event), _state(2)), [sound])

    def test_a_charge_full_on_one_tick_and_let_go_on_the_next_still_sounds(self) -> None:
        self.assertEqual(
            self._heard(_state(1, charge=CHARGE_MAX), _state(2, PetanqueEvent.THROW, Phase.MOVING)),
            [Sound.BALL_THROWN, Sound.CHARGE_FULL],
        )

    def test_a_frame_with_no_ticks_plays_nothing(self) -> None:
        self.assertEqual(self._heard(), [])

    def test_a_full_charge_sounds_once_until_it_is_let_go(self) -> None:
        self.assertEqual(self._heard(_state(1, charge=0.5)), [])
        self.assertEqual(self._heard(_state(2, charge=CHARGE_MAX)), [Sound.CHARGE_FULL])
        self.assertEqual(self._heard(_state(3, charge=CHARGE_MAX)), [])  # still held
        self._heard(_state(4, PetanqueEvent.THROW, Phase.MOVING))  # let go: the charge is back to 0
        self.assertEqual(self._heard(_state(5, charge=CHARGE_MAX)), [Sound.CHARGE_FULL])

    def test_a_round_with_no_points_sounds_as_it_ends_and_not_through_its_pause(self) -> None:
        self._heard(_state(1, phase=Phase.MOVING, jack=JACK_OUT))
        self.assertEqual(self._heard(_state(2, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [Sound.ROUND_VOID])
        self.assertEqual(self._heard(_state(3, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [])

    def test_a_round_with_points_leaves_its_sound_to_the_goal(self) -> None:
        self._heard(_state(1, phase=Phase.MOVING, balls=HELD))
        self.assertEqual(self._heard(_state(2, phase=Phase.ROUND_OVER, balls=HELD)), [])

    def test_the_end_of_a_round_sounds_even_when_the_state_it_ended_in_was_lost(self) -> None:
        # the guest got tick 1, lost tick 2, where the round ended, by UDP, and got tick 3
        self._heard(_state(1, phase=Phase.MOVING, jack=JACK_OUT))
        self.assertEqual(self._heard(_state(3, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [Sound.ROUND_VOID])

    def test_a_new_round_sounds_as_the_serve_does_and_a_turn_passing_does_not(self) -> None:
        self._heard(_state(1, phase=Phase.ROUND_OVER, balls=HELD))
        self.assertEqual(self._heard(_state(2)), [Sound.PUCK_SERVED])
        self._heard(_state(3, phase=Phase.MOVING))
        self.assertEqual(self._heard(_state(4)), [])  # everything stopped: the other seat throws

    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        # the old match ended in a round's pause, with a hit on and a full charge
        self._heard(_state(9, PetanqueEvent.BALL_HIT, Phase.ROUND_OVER, CHARGE_MAX, JACK_OUT))
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1)), [])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])

    def test_a_first_state_that_already_shows_them_is_the_one_before_and_says_nothing(self) -> None:
        first = _state(1, PetanqueEvent.JACK_HIT, Phase.ROUND_OVER, CHARGE_MAX, JACK_OUT)
        self.sounds.start(first)
        self.assertEqual(self._heard(replace(first, tick=2)), [])


class PetanqueSoundsOfARealMatchTest(unittest.TestCase):
    """The sounds of states a PetanqueSimulation made, one tick per frame, as the screen hears them."""

    def _start(self, spots: tuple[tuple[float, float], ...]) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)
        self.simulation: PetanqueSimulation = PetanqueSimulation(spots)
        self.state: PetanqueState = self.simulation.initial_state()
        self.sounds: PetanqueSounds = PetanqueSounds()
        self.sounds.start(self.state)

    def _step(self, intent: PlayerIntent = PlayerIntent()) -> None:
        """The thrower plays `intent`, the other seat nothing; the sounds hear the tick."""
        intents = (intent, PlayerIntent()) if self.state.thrower == 0 else (PlayerIntent(), intent)
        self.state = self.simulation.update(self.state.tick + 1, intents, DT)
        self.sounds.hear((self.state,))

    def _throw(self, charge_ticks: int, turn: float = 0.0, turn_ticks: int = 0) -> None:
        """The thrower turns, charges and lets go, and everything settles."""
        for _ in range(turn_ticks):
            self._step(PlayerIntent(turn=turn))
        for _ in range(charge_ticks):
            self._step(PlayerIntent(charging=True))
        self._step(PlayerIntent(released=True))
        for _ in range(SETTLE_TICKS):
            if self.state.phase is not Phase.MOVING:
                return
            self._step()
        self.fail(f"still moving after {SETTLE_TICKS} ticks")

    def test_a_throw_sounds_as_it_leaves_and_lands(self) -> None:
        self._start(AWAY)
        self._throw(HALF_TICKS)
        self.assertEqual(self.audio.played, [Sound.BALL_THROWN, Sound.BALL_LANDED])

    def test_a_ball_that_rolls_into_another_clacks(self) -> None:
        self._start(AWAY)
        self._throw(HALF_TICKS)
        self.audio.played.clear()
        self._throw(SHORT_OF_HALF_TICKS)
        self.assertEqual(self.audio.played, [Sound.BALL_THROWN, Sound.BALL_LANDED, Sound.BALLS_CLACK])

    def test_a_ball_that_rolls_into_the_jack_hits_it(self) -> None:
        self._start(AHEAD)
        self._throw(HALF_TICKS)  # lands short of the jack and rolls into it
        self.assertEqual(self.audio.played, [Sound.BALL_THROWN, Sound.BALL_LANDED, Sound.JACK_HIT])

    def test_holding_the_charge_sounds_once_as_it_gets_full(self) -> None:
        self._start(AWAY)
        for _ in range(2 * CHARGE_TICKS):  # twice as long as a full charge takes
            self._step(PlayerIntent(charging=True))
        self.assertEqual(self.audio.played, [Sound.CHARGE_FULL])

    def test_a_jack_knocked_off_the_field_sounds_out_then_void_then_a_new_round(self) -> None:
        angle = STRAIGHT - AIM_LIMIT
        reach = (CIRCLE_X - 1.0) / -math.cos(angle)  # the jack 1 unit inside the left edge, along the aim's limit
        landing = reach - BALL_RADIUS - JACK_RADIUS - 10.0  # lands just short of the jack, and rolls into it
        self._start(((CIRCLE_X + reach * math.cos(angle), CIRCLE_Y + reach * math.sin(angle)),))
        self._throw(round((landing - MIN_RANGE) / (MAX_RANGE - MIN_RANGE) * CHARGE_TICKS), -1.0, TURN_TICKS)
        for _ in range(ROUND_PAUSE_TICKS):
            self._step()
        self.assertEqual(
            self.audio.played,
            [Sound.BALL_THROWN, Sound.BALL_LANDED, Sound.JACK_HIT, Sound.BALL_OUT, Sound.ROUND_VOID, Sound.PUCK_SERVED],
        )


if __name__ == "__main__":
    unittest.main()
