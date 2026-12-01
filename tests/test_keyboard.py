import unittest
from collections.abc import Sequence

import pygame

from party.core.commands import Aim, Charge, Command, Move, Neutral, PlayerIntent, Release, Undo
from party.core.keyboard import BACK_KEY, DEBUG_KEY, KeyBindings, KeyboardController
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState

STATE: HockeyState = HockeySimulation().initial_state()  # the keyboard never reads it; any will do


def _intent_after(commands: Sequence[Command]) -> PlayerIntent:
    intent = PlayerIntent()
    for command in commands:
        command.execute(intent)
    return intent


class KeyboardControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.keyboard = KeyboardController()

    def poll(self, tick: int = 1) -> list[Command]:
        return list(self.keyboard.poll(tick, STATE))  # a copy: the keyboard reuses its list

    def test_no_keys_no_commands(self) -> None:
        self.assertEqual(self.poll(), [])

    def test_holding_a_key_moves_once_and_letting_go_stops(self) -> None:
        self.keyboard.press(pygame.K_w)
        self.assertEqual(self.poll(1), [Move(1, 0.0, -1.0)])
        self.assertEqual(self.poll(2), [])  # still held: the intent keeps the last Move
        self.keyboard.release(pygame.K_w)
        self.assertEqual(self.poll(3), [Move(3, 0.0, 0.0)])

    def test_wasd_gives_each_direction_and_the_diagonals(self) -> None:
        cases: dict[tuple[int, ...], tuple[float, float]] = {
            (pygame.K_w,): (0.0, -1.0),
            (pygame.K_s,): (0.0, 1.0),
            (pygame.K_a,): (-1.0, 0.0),
            (pygame.K_d,): (1.0, 0.0),
            (pygame.K_w, pygame.K_d): (1.0, -1.0),
            (pygame.K_s, pygame.K_a): (-1.0, 1.0),
        }
        for keys, (x, y) in cases.items():
            with self.subTest(keys=keys):
                keyboard = KeyboardController()
                for key in keys:
                    keyboard.press(key)
                self.assertEqual(keyboard.poll(1, STATE), [Move(1, x, y)])

    def test_opposite_keys_cancel_out(self) -> None:
        self.keyboard.press(pygame.K_a)
        self.assertEqual(self.poll(1), [Move(1, -1.0, 0.0)])
        self.keyboard.press(pygame.K_d)
        self.assertEqual(self.poll(2), [Move(2, 0.0, 0.0)])
        self.keyboard.release(pygame.K_a)
        self.assertEqual(self.poll(3), [Move(3, 1.0, 0.0)])

    def test_a_movement_tap_between_two_ticks_moves_nothing(self) -> None:
        """The axes are what is held when the tick runs; only the space bar's presses are queued."""
        self.keyboard.press(pygame.K_d)
        self.keyboard.release(pygame.K_d)
        self.assertEqual(self.poll(), [])

    def test_q_and_e_turn_the_aim(self) -> None:
        self.keyboard.press(pygame.K_q)
        self.assertEqual(self.poll(1), [Aim(1, -1.0)])
        self.keyboard.release(pygame.K_q)
        self.keyboard.press(pygame.K_e)
        self.assertEqual(self.poll(2), [Aim(2, 1.0)])

    def test_space_charges_and_releasing_it_shoots(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.assertEqual(self.poll(1), [Charge(1)])
        self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(2), [Release(2)])

    def test_a_tap_shorter_than_a_frame_still_shoots(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.release(pygame.K_SPACE)
        commands = self.poll()
        self.assertEqual(commands, [Charge(1), Release(1)])
        self.assertTrue(_intent_after(commands).released)

    def test_queued_presses_keep_their_order_and_take_the_tick_of_the_poll(self) -> None:
        for _ in range(2):
            self.keyboard.press(pygame.K_SPACE)
            self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(7), [Charge(7), Release(7), Charge(7), Release(7)])

    def test_a_repeated_press_of_a_held_key_changes_nothing(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.press(pygame.K_SPACE)
        self.assertEqual(self.poll(), [Charge(1)])

    def test_a_release_without_its_press_changes_nothing(self) -> None:
        self.keyboard.release(pygame.K_SPACE)  # pressed before the window had focus
        self.keyboard.release(pygame.K_w)
        self.assertEqual(self.poll(), [])

    def test_u_asks_to_undo_once_on_the_way_down(self) -> None:
        self.keyboard.press(pygame.K_u)
        self.assertEqual(self.poll(1), [Undo(1)])
        self.keyboard.press(pygame.K_u)  # a repeat while held
        self.keyboard.release(pygame.K_u)
        self.assertEqual(self.poll(2), [])

    def test_an_undo_key_held_as_play_starts_does_not_undo(self) -> None:
        self.keyboard.hold_pressed({pygame.K_u}.__contains__)
        self.assertEqual(self.poll(1), [])
        self.keyboard.release(pygame.K_u)
        self.keyboard.press(pygame.K_u)
        self.assertEqual(self.poll(2), [Undo(2)])

    def test_keys_without_an_action_are_ignored(self) -> None:
        self.keyboard.press(pygame.K_x)
        self.keyboard.release(pygame.K_x)
        self.assertEqual(self.poll(), [])

    def test_letting_go_sends_neutral_and_forgets_the_held_keys(self) -> None:
        self.keyboard.press(pygame.K_w)
        self.keyboard.press(pygame.K_SPACE)
        held = self.poll(1)
        self.keyboard.let_go()
        commands = self.poll(2)
        self.assertEqual(commands, [Neutral(2)])
        self.assertEqual(_intent_after([*held, *commands]), PlayerIntent())
        self.keyboard.release(pygame.K_w)  # releases that arrive late change nothing
        self.keyboard.release(pygame.K_SPACE)  # and do not shoot
        self.assertEqual(self.poll(3), [])

    def test_a_release_just_before_letting_go_does_not_shoot(self) -> None:
        """In case the system sends the releases before the focus loss, in the same frame."""
        self.keyboard.press(pygame.K_SPACE)
        self.poll(1)
        self.keyboard.release(pygame.K_SPACE)
        self.keyboard.let_go()
        commands = self.poll(2)
        self.assertEqual(commands, [Neutral(2)])
        self.assertFalse(_intent_after(commands).released)

    def test_keys_pressed_after_letting_go_count_after_the_neutral(self) -> None:
        self.keyboard.let_go()
        self.keyboard.press(pygame.K_d)
        commands = self.poll()
        self.assertEqual(commands, [Neutral(1), Move(1, 1.0, 0.0)])
        self.assertEqual(_intent_after(commands).move_x, 1.0)

    def test_movement_and_turning_keys_held_as_play_starts_count_at_once(self) -> None:
        self.keyboard.let_go()  # as play stops, before the menu
        self.keyboard.hold_pressed({pygame.K_w, pygame.K_d, pygame.K_e}.__contains__)
        commands = self.poll()
        self.assertEqual(commands, [Neutral(1), Move(1, 1.0, -1.0), Aim(1, 1.0)])

    def test_a_charge_key_held_as_play_starts_neither_charges_nor_shoots(self) -> None:
        self.keyboard.hold_pressed({pygame.K_SPACE}.__contains__)
        self.assertEqual(self.poll(1), [])
        self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(2), [])

    def test_a_key_held_as_play_starts_stops_when_it_goes_up(self) -> None:
        self.keyboard.hold_pressed({pygame.K_d}.__contains__)
        self.assertEqual(self.poll(1), [Move(1, 1.0, 0.0)])
        self.keyboard.release(pygame.K_d)
        self.assertEqual(self.poll(2), [Move(2, 0.0, 0.0)])

    def test_keys_held_as_play_starts_without_an_action_are_ignored(self) -> None:
        self.keyboard.hold_pressed({pygame.K_RETURN, BACK_KEY}.__contains__)
        self.assertEqual(self.poll(), [])


class TapToChargeTest(unittest.TestCase):
    """The accessible mode (#80): one tap starts the charge and the next shoots, so nobody has to
    hold the key down."""

    def setUp(self) -> None:
        self.keyboard = KeyboardController(tap_to_charge=True)

    def tap(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.release(pygame.K_SPACE)

    def poll(self, tick: int = 1) -> list[Command]:
        return list(self.keyboard.poll(tick, STATE))

    def test_the_first_tap_charges_and_the_second_shoots(self) -> None:
        self.tap()
        commands = self.poll(1)
        self.assertEqual(commands, [Charge(1)])
        self.assertTrue(_intent_after(commands).charging)
        self.assertEqual(self.poll(2), [])  # the charge goes on with the key up
        self.tap()
        self.assertEqual(self.poll(3), [Release(3)])

    def test_letting_the_key_up_does_not_shoot(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.assertEqual(self.poll(1), [Charge(1)])
        self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(2), [])

    def test_two_taps_between_two_ticks_charge_and_shoot_in_order(self) -> None:
        self.tap()
        self.tap()
        self.assertEqual(self.poll(), [Charge(1), Release(1)])

    def test_a_repeated_press_of_the_held_key_does_not_shoot(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.press(pygame.K_SPACE)  # the system repeats a key held down
        self.assertEqual(self.poll(), [Charge(1)])

    def test_after_letting_go_the_next_tap_charges_again(self) -> None:
        """The Neutral of a pause or a match end drops the charge, so the next tap starts one
        instead of shooting a charge that is no longer there."""
        self.tap()
        self.poll(1)
        self.keyboard.let_go()
        self.assertEqual(self.poll(2), [Neutral(2)])
        self.tap()
        self.assertEqual(self.poll(3), [Charge(3)])

    def test_the_other_keys_work_as_before(self) -> None:
        self.keyboard.press(pygame.K_d)
        self.keyboard.press(pygame.K_e)
        self.assertEqual(self.poll(), [Move(1, 1.0, 0.0), Aim(1, 1.0)])


class KeyBindingsTest(unittest.TestCase):
    def test_remapped_keys_give_the_same_commands(self) -> None:
        arrows = KeyBindings(
            up=pygame.K_UP, down=pygame.K_DOWN, left=pygame.K_LEFT, right=pygame.K_RIGHT,
            turn_left=pygame.K_COMMA, turn_right=pygame.K_PERIOD, charge=pygame.K_RETURN,
        )
        keyboard = KeyboardController(arrows)
        keyboard.press(pygame.K_a)  # no longer bound
        keyboard.press(pygame.K_LEFT)
        keyboard.press(pygame.K_RETURN)
        self.assertEqual(keyboard.poll(1, STATE), [Charge(1), Move(1, -1.0, 0.0)])

    def test_one_key_for_two_actions_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            KeyBindings(charge=pygame.K_w)

    def test_the_keys_the_game_keeps_are_refused(self) -> None:
        for name, key in {"back": BACK_KEY, "debug": DEBUG_KEY}.items():
            with self.subTest(name), self.assertRaises(ValueError):
                KeyBindings(charge=key)


if __name__ == "__main__":
    unittest.main()
