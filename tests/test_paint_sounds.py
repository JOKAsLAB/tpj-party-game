import math
import unittest
from dataclasses import replace

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.services import Sound, services
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.simulation import MATCH_TICKS, PaintSimulation
from party.minigames.paint.sounds import PaintSounds
from party.minigames.paint.state import FULL_CHARGE, USUAL_SHOT, PaintEvent, PaintState, PickupState
from tests.doubles import RecordingAudio

OPENING: PaintState = PaintSimulation().initial_state()  # no pick-up, no charge, the usual shots, no events
PICKUP: PickupState = PickupState(SHOTS.prototypes[1].kind, 400, 300)
FAST: int = SHOTS.prototypes[1].kind
WIDE: int = SHOTS.prototypes[2].kind
DT: float = 1 / TICK_RATE


def _state(
    tick: int, events: PaintEvent = PaintEvent(0), pickup: PickupState | None = None,
    shots: tuple[int, int] = (USUAL_SHOT, USUAL_SHOT), charges: tuple[float, float] = (0.0, 0.0),
) -> PaintState:
    """A state of tick `tick` with `events`, `pickup` on the floor, and each seat holding its kind
    of shot in `shots` and its charge in `charges`."""
    left, right = OPENING.players
    players = (replace(left, shot=shots[0], charge=charges[0]), replace(right, shot=shots[1], charge=charges[1]))
    return replace(OPENING, tick=tick, events=events, pickup=pickup, players=players)


class PaintSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: PaintSounds = PaintSounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: PaintState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played

    def test_each_event_has_its_own_sound(self) -> None:
        for event, sound in (
            (PaintEvent.SHOT, Sound.PAINT_SHOT),
            (PaintEvent.SPLAT, Sound.PAINT_SPLAT),
            (PaintEvent.DRIP, Sound.PAINT_DRIP),
        ):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event)), [sound])

    def test_events_of_one_tick_play_each_sound(self) -> None:
        self.assertCountEqual(
            self._heard(_state(1, PaintEvent.SHOT | PaintEvent.SPLAT | PaintEvent.DRIP)),
            [Sound.PAINT_SHOT, Sound.PAINT_SPLAT, Sound.PAINT_DRIP],
        )

    def test_the_same_event_on_ticks_in_a_row_sounds_each_time(self) -> None:
        # unlike a hockey contact, a bit here is a fact of one tick: two shots in a row are two shots
        self.assertEqual(self._heard(_state(1, PaintEvent.SHOT)), [Sound.PAINT_SHOT])
        self.assertEqual(self._heard(_state(2, PaintEvent.SHOT)), [Sound.PAINT_SHOT])

    def test_each_sound_plays_at_most_once_a_frame(self) -> None:
        self.assertEqual(self._heard(_state(1, PaintEvent.SPLAT), _state(2, PaintEvent.SPLAT)), [Sound.PAINT_SPLAT])

    def test_an_event_in_any_state_of_the_frame_sounds(self) -> None:
        # a slow frame ran two ticks: the bit may be on the older state only, or on the newer
        self.assertEqual(self._heard(_state(1, PaintEvent.SHOT), _state(2)), [Sound.PAINT_SHOT])
        self.assertEqual(self._heard(_state(3), _state(4, PaintEvent.SPLAT)), [Sound.PAINT_SPLAT])

    def test_both_seats_changing_in_one_frame_sound_once(self) -> None:
        self._heard(_state(1, shots=(FAST, WIDE)))
        self.assertCountEqual(
            self._heard(_state(2, charges=(FULL_CHARGE, FULL_CHARGE))), [Sound.POWERUP_ENDED, Sound.CHARGE_FULL]
        )

    def test_a_frame_with_no_ticks_plays_nothing(self) -> None:
        self.assertEqual(self._heard(), [])

    def test_a_pick_up_sounds_when_it_shows_and_not_while_it_waits(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, pickup=PICKUP)), [Sound.POWERUP_SHOWN])
        self.assertEqual(self._heard(_state(3, pickup=PICKUP), _state(4, pickup=PICKUP)), [])

    def test_a_pick_up_taken_plays_the_power_up_sound(self) -> None:
        self._heard(_state(1, pickup=PICKUP))
        self.assertEqual(self._heard(_state(2, shots=(FAST, USUAL_SHOT))), [Sound.POWERUP_TAKEN])

    def test_a_pick_up_taken_sounds_even_when_the_state_it_left_in_was_lost(self) -> None:
        # the guest got tick 1, lost tick 2, where the pick-up was taken, by UDP, and got tick 3
        self._heard(_state(1, pickup=PICKUP))
        self.assertEqual(self._heard(_state(3, shots=(FAST, USUAL_SHOT))), [Sound.POWERUP_TAKEN])

    def test_a_kind_of_shot_running_out_sounds(self) -> None:
        self._heard(_state(1, shots=(USUAL_SHOT, FAST)))
        self.assertEqual(self._heard(_state(2, shots=(USUAL_SHOT, FAST))), [])
        self.assertEqual(self._heard(_state(3)), [Sound.POWERUP_ENDED])

    def test_a_kind_of_shot_swapped_for_another_is_taken_not_ended(self) -> None:
        self._heard(_state(1, pickup=PICKUP, shots=(FAST, USUAL_SHOT)))
        self.assertEqual(self._heard(_state(2, shots=(WIDE, USUAL_SHOT))), [Sound.POWERUP_TAKEN])

    def test_a_full_charge_sounds_once_until_it_is_let_go(self) -> None:
        self.assertEqual(self._heard(_state(1, charges=(0.5, 0.0))), [])
        self.assertEqual(self._heard(_state(2, charges=(FULL_CHARGE, 0.0))), [Sound.CHARGE_FULL])
        self.assertEqual(self._heard(_state(3, charges=(FULL_CHARGE, 0.0))), [])  # still held
        self._heard(_state(4, PaintEvent.SHOT))  # let go: the charge is back to 0
        self.assertEqual(self._heard(_state(5, charges=(FULL_CHARGE, 0.0))), [Sound.CHARGE_FULL])

    def test_each_seat_has_its_own_full_charge(self) -> None:
        self._heard(_state(1, charges=(FULL_CHARGE, 0.0)))
        self.assertEqual(self._heard(_state(2, charges=(FULL_CHARGE, FULL_CHARGE))), [Sound.CHARGE_FULL])

    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        # the old match ended with a pick-up on the floor, a kind held and a full charge
        self._heard(_state(9, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0)))
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1)), [])
        self.assertEqual(self._heard(_state(2, pickup=PICKUP)), [Sound.POWERUP_SHOWN])

    def test_a_first_state_that_already_shows_them_is_the_one_before_and_says_nothing(self) -> None:
        self.sounds.start(_state(1, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0)))
        self.assertEqual(
            self._heard(_state(2, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0))), [],
        )


class PaintSoundsOfARealMatchTest(unittest.TestCase):
    """The sounds of states a PaintSimulation made, one tick per frame, as the screen hears them."""

    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)
        self.simulation: PaintSimulation = PaintSimulation()
        self.state: PaintState = self.simulation.initial_state()
        self.sounds: PaintSounds = PaintSounds()
        self.sounds.start(self.state)

    def _play(self, intent: PlayerIntent, ticks: int = 1) -> None:
        """Seat 0 follows `intent` for `ticks`, seat 1 stands still; the sounds hear each tick."""
        for _ in range(ticks):
            self.state = self.simulation.update(self.state.tick + 1, (intent, PlayerIntent()), DT)
            self.sounds.hear((self.state,))

    def test_a_shot_sounds_as_it_leaves_lands_and_drips(self) -> None:
        self._play(PlayerIntent(released=True))
        self._play(PlayerIntent(), 2 * TICK_RATE)  # the ball lands within 1 s, and its drops a third of a second later
        self.assertEqual(self.audio.played, [Sound.PAINT_SHOT, Sound.PAINT_SPLAT, Sound.PAINT_DRIP])

    def test_holding_the_charge_sounds_once_as_it_gets_full(self) -> None:
        self._play(PlayerIntent(charging=True), 2 * TICK_RATE)  # twice as long as a full charge takes
        self.assertEqual(self.audio.played, [Sound.CHARGE_FULL])

    def test_a_pick_up_sounds_as_it_shows_is_taken_and_runs_out(self) -> None:
        for _ in range(MATCH_TICKS):
            if self.state.pickup is not None:
                break
            self._play(PlayerIntent())
        for _ in range(MATCH_TICKS):  # seat 0 walks straight to it: the tests' arena has no blocks
            pickup, player = self.state.pickup, self.state.players[0]
            if pickup is None:
                break
            distance = math.hypot(pickup.x - player.x, pickup.y - player.y)
            self._play(PlayerIntent(move_x=(pickup.x - player.x) / distance, move_y=(pickup.y - player.y) / distance))
        self._play(PlayerIntent(), round((SHOTS.lasts_seconds + 1) * TICK_RATE))  # runs out before the next shows
        self.assertEqual(self.audio.played, [Sound.POWERUP_SHOWN, Sound.POWERUP_TAKEN, Sound.POWERUP_ENDED])

    def test_a_pick_up_nobody_takes_stays_till_the_end_and_sounds_once(self) -> None:
        self._play(PlayerIntent(), MATCH_TICKS)
        self.assertEqual(self.audio.played, [Sound.POWERUP_SHOWN])


if __name__ == "__main__":
    unittest.main()
