import unittest
from dataclasses import replace

from party.core.services import Sound, services
from party.minigames.hockey.simulation import HockeySimulation, serve_spot
from party.minigames.hockey.sounds import HockeySounds
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from tests.doubles import RecordingAudio

OPENING: HockeyState = HockeySimulation().initial_state()  # the puck at rest on the centre line, no events
PADDLE: HockeyEvent = HockeyEvent.PUCK_HIT_PADDLE
WALL: HockeyEvent = HockeyEvent.PUCK_HIT_WALL


def _state(tick: int, events: HockeyEvent = HockeyEvent(0), waiting_for: int | None = None) -> HockeyState:
    """A state of tick `tick` with `events`; with `waiting_for`, the puck rests on that seat's
    serve spot, else it slides in the middle of the ice."""
    if waiting_for is None:
        puck = PuckState(400.0, 300.0, 100.0, 0.0)
    else:
        x, y = serve_spot(waiting_for)
        puck = PuckState(x, y, 0.0, 0.0)
    return replace(OPENING, tick=tick, events=events, puck=puck)


class HockeySoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: HockeySounds = HockeySounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: HockeyState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played

    def test_each_kind_of_hit_has_its_own_sound(self) -> None:
        for event, sound in (
            (PADDLE, Sound.PUCK_HIT_PADDLE),
            (WALL, Sound.PUCK_HIT_WALL),
            (HockeyEvent.POWERUP_TAKEN, Sound.POWERUP_TAKEN),
        ):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event)), [sound])

    def test_two_kinds_of_hit_in_one_tick_play_both(self) -> None:
        self.assertCountEqual(self._heard(_state(1, PADDLE | WALL)), [Sound.PUCK_HIT_PADDLE, Sound.PUCK_HIT_WALL])

    def test_a_contact_that_lasts_several_ticks_sounds_once_on_its_first(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, PADDLE), _state(3, PADDLE)), [Sound.PUCK_HIT_PADDLE])
        self.assertEqual(self._heard(_state(4, PADDLE)), [])  # still the same contact, in the next frame

    def test_a_new_contact_after_a_tick_without_one_sounds_again(self) -> None:
        self._heard(_state(1, WALL))
        self.assertEqual(self._heard(_state(2), _state(3, WALL)), [Sound.PUCK_HIT_WALL])

    def test_each_sound_plays_at_most_once_a_frame(self) -> None:
        self.assertEqual(self._heard(_state(1, WALL), _state(2), _state(3, WALL)), [Sound.PUCK_HIT_WALL])

    def test_a_frame_with_no_ticks_plays_nothing(self) -> None:
        self.assertEqual(self._heard(), [])

    def test_the_goal_and_the_serve_bit_play_none_of_these_sounds(self) -> None:
        # the goal sounds from GOAL_SCORED (ADR 0033); the serve from the puck that waits, below
        self.assertEqual(self._heard(_state(1, HockeyEvent.GOAL | HockeyEvent.SERVE)), [])

    def test_the_serve_sounds_on_the_first_state_with_the_puck_waiting(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, HockeyEvent.SERVE, waiting_for=0)), [Sound.PUCK_SERVED])
        self.assertEqual(self._heard(_state(3, waiting_for=0), _state(4, waiting_for=0)), [])

    def test_a_puck_served_again_where_it_already_waits_says_nothing_new(self) -> None:
        self._heard(_state(1, HockeyEvent.SERVE, waiting_for=1))
        self.assertEqual(self._heard(_state(2, HockeyEvent.SERVE, waiting_for=1)), [])

    def test_the_serve_sounds_even_when_the_state_with_its_bit_was_lost(self) -> None:
        # the guest got tick 1, lost the serve's tick 2 by UDP, and got tick 3
        self._heard(_state(1))
        self.assertEqual(self._heard(_state(3, waiting_for=0)), [Sound.PUCK_SERVED])

    def test_the_next_serve_sounds_again_once_the_puck_has_moved(self) -> None:
        self._heard(_state(1, waiting_for=0))
        self.assertIn(Sound.PUCK_SERVED, self._heard(_state(2, PADDLE), _state(3), _state(4, waiting_for=1)))

    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        self._heard(_state(9, PADDLE, waiting_for=0))  # the old match ended with a contact, the puck waiting
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1, PADDLE)), [Sound.PUCK_HIT_PADDLE])
        self.assertEqual(self._heard(_state(2, waiting_for=0)), [Sound.PUCK_SERVED])

    def test_a_first_state_that_already_waits_is_the_one_before_and_says_nothing(self) -> None:
        self.sounds.start(_state(1, PADDLE, waiting_for=1))
        self.assertEqual(self._heard(_state(2, PADDLE, waiting_for=1)), [])


if __name__ == "__main__":
    unittest.main()
