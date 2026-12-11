import unittest
from collections.abc import Sequence

import pygame

from party.core.codes import OTHER_KEY
from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR
from party.core.keyboard import BACK_KEY
from party.core.services import Sound
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH
from party.screens.menu_panel import CHOSEN_COLOUR
from party.screens.menus import ChangingMenuScreen, MainMenuScreen, MenuItem, MenuScreen, key_symbol
from tests.screen_doubles import SIZE, colour_mask, record_sounds


class MenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.actions: list[str] = []
        self.menu: MenuScreen = MenuScreen("TITLE", (
            MenuItem("first", FlowEvent.PLAY),
            MenuItem("second", FlowEvent.REMATCH, lambda: self.actions.append("second")),
            MenuItem("third", FlowEvent.QUIT),
        ))
        self.menu.enter()

    def test_down_and_up_move_the_choice_and_wrap_around(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_UP)
        self.menu.key_down(pygame.K_UP)
        self.assertEqual(self.menu.chosen.label, "third")
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_w_and_s_move_the_choice_too(self) -> None:
        self.menu.key_down(pygame.K_s)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_w)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_moving_the_choice_tells_the_flow_nothing(self) -> None:
        for key in (pygame.K_DOWN, pygame.K_UP, pygame.K_x):
            self.assertIsNone(self.menu.key_down(key))

    def test_enter_space_and_the_keypad_enter_confirm(self) -> None:
        for key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.assertIs(self.menu.key_down(key), FlowEvent.PLAY)

    def test_confirming_runs_the_options_action_once(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.actions, [])  # choosing is not confirming
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.actions, ["second"])

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)

    def test_moving_confirming_and_going_back_each_sound_and_other_keys_do_not(self) -> None:
        audio = record_sounds(self)
        for key in (pygame.K_DOWN, pygame.K_w, pygame.K_x, pygame.K_RETURN, BACK_KEY):
            self.menu.key_down(key)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_with_one_option_the_arrows_move_nothing_so_say_nothing(self) -> None:
        alone = MenuScreen("TITLE", (MenuItem("only", FlowEvent.PLAY),))
        alone.enter()
        audio = record_sounds(self)
        alone.key_down(pygame.K_DOWN)
        alone.key_down(pygame.K_UP)
        self.assertEqual(audio.played, [])

    def test_each_visit_starts_on_the_first_option(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.menu.exit()
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")

    def test_a_menu_without_options_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MenuScreen("TITLE", ())

    def test_only_the_chosen_option_takes_the_chosen_colour(self) -> None:
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = colour_mask(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = colour_mask(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(first and second)
        self.assertGreater(second[0].top, first[0].top)  # the colour went down with the choice

    def test_the_choice_shows_without_colour_too(self) -> None:
        """The marker goes with the choice, so with the colours taken away the two menus still
        differ. A pixel of text, whatever its colour, is never exactly the backdrop's colour."""
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = colour_mask(surface, BACKDROP_COLOUR)  # where nothing is written
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = colour_mask(surface, BACKDROP_COLOUR)
        self.assertLess(first.overlap_area(second, (0, 0)), first.count())


class ChangingMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.wide: bool = True
        self.menu: ChangingMenuScreen = ChangingMenuScreen("TITLE", self._options)

    def _options(self) -> tuple[MenuItem, ...]:
        first = MenuItem("first", FlowEvent.PLAY)
        return (first, MenuItem("second", FlowEvent.QUIT)) if self.wide else (first,)

    def test_the_options_are_read_again_on_each_visit(self) -> None:
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first", "second"])
        self.wide = False
        self.assertEqual(len(self.menu.items), 2)  # nothing changes until the next visit
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first"])

    def test_the_panel_shows_the_options_of_this_visit(self) -> None:
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self.menu.enter()
        self.menu.draw(surface)
        wide = pygame.image.tobytes(surface, "RGB")
        self.wide = False
        self.menu.enter()
        self.menu.draw(surface)
        self.assertNotEqual(pygame.image.tobytes(surface, "RGB"), wide)

    def test_the_choice_stays_on_an_option_that_exists(self) -> None:
        self.menu.enter()
        self.menu.key_down(pygame.K_DOWN)
        self.wide = False
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")


class MainMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.menu: MainMenuScreen = MainMenuScreen()
        self.menu.enter()

    def test_play_comes_first(self) -> None:
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.PLAY)

    def test_esc_chooses_quit_without_quitting(self) -> None:
        self.assertIsNone(self.menu.key_down(BACK_KEY))
        self.assertIs(self.menu.chosen.event, FlowEvent.QUIT)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_sounds_as_the_choice_moving_because_nothing_went_back(self) -> None:
        audio = record_sounds(self)
        self.menu.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE])

    def test_esc_with_quit_already_chosen_moves_nothing_so_says_nothing(self) -> None:
        audio = record_sounds(self)
        self.menu.key_down(pygame.K_DOWN)  # "Sair"
        self.menu.key_down(BACK_KEY)
        self.menu.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE])
        self.assertIs(self.menu.chosen.event, FlowEvent.QUIT)


def _keys(word: str) -> list[int]:
    """The keys of a word's letters, as a keyboard sends them: pygame's K_a to K_z."""
    return [getattr(pygame, f"K_{letter}") for letter in word]


class MainMenuCodesTest(unittest.TestCase):
    """The codes typed on the main menu, read by the NDFA (P5 pp.11-13; #40)."""

    def setUp(self) -> None:
        self.unlocked: list[str] = []
        self.menu: MainMenuScreen = MainMenuScreen({
            "coral": lambda: self.unlocked.append("coral"), "cobre": lambda: self.unlocked.append("cobre"),
        })
        self.menu.enter()

    def _type(self, keys: Sequence[int]) -> list[FlowEvent | None]:
        return [self.menu.key_down(key) for key in keys]

    def test_a_letter_key_is_its_letter_and_any_other_key_one_other_symbol(self) -> None:
        self.assertEqual(key_symbol(pygame.K_c), "c")
        for key in (pygame.K_RETURN, pygame.K_UP, BACK_KEY, pygame.K_1, pygame.K_F3):
            with self.subTest(key=key):
                self.assertEqual(key_symbol(key), OTHER_KEY)

    def test_a_code_typed_does_what_it_unlocks_once(self) -> None:
        self._type(_keys("cobre"))
        self.assertEqual(self.unlocked, ["cobre"])

    def test_two_codes_with_a_prefix_in_common_both_work(self) -> None:
        self._type(_keys("cocoral") + _keys("cobre"))
        self.assertEqual(self.unlocked, ["coral", "cobre"])

    def test_a_code_broken_by_another_key_unlocks_nothing(self) -> None:
        self._type([*_keys("cor"), pygame.K_DOWN, *_keys("al")])
        self.assertEqual(self.unlocked, [])

    def test_the_letters_of_a_code_do_nothing_to_the_menu(self) -> None:
        self.assertEqual(self._type(_keys("coral")), [None] * len("coral"))
        self.assertIs(self.menu.chosen.event, FlowEvent.PLAY)

    def test_the_menu_keys_still_work_while_a_code_is_typed(self) -> None:
        self._type(_keys("cor"))
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.PLAY)

    def test_a_code_sounds_and_says_so_under_the_menu(self) -> None:
        audio = record_sounds(self)
        self.assertIsNone(self.menu.notice)
        self._type(_keys("coral"))
        self.assertEqual(audio.played, [Sound.CODE_ACCEPTED])
        self.assertIsNotNone(self.menu.notice)

    def test_the_notice_is_drawn_under_the_menu(self) -> None:
        surface = pygame.Surface(SIZE)
        self._type(_keys("coral"))
        self.menu.draw(surface)
        notice = self.menu.notice
        assert notice is not None
        box = pygame.Rect(notice.node.offset, notice.node.size)
        self.assertLessEqual(box.bottom, SIZE[1])
        self.assertEqual(tuple(surface.get_at(box.topleft))[:3], BACKDROP_COLOUR)

    def test_each_visit_starts_with_no_code_typed_and_no_notice(self) -> None:
        self._type(_keys("coral"))
        self._type(_keys("cob"))
        self.menu.enter()
        self.assertIsNone(self.menu.notice)
        self._type(_keys("re"))
        self.assertEqual(self.unlocked, ["coral"])

    def test_with_no_codes_letters_do_nothing(self) -> None:
        menu = MainMenuScreen()
        menu.enter()
        self.assertEqual([menu.key_down(key) for key in _keys("coral")], [None] * len("coral"))
        self.assertIsNone(menu.notice)


if __name__ == "__main__":
    unittest.main()
