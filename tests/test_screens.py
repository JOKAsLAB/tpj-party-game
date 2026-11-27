import unittest
from collections.abc import Sequence

import pygame

from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.core.state import MinigameId
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.rooms import ROOM_TIMEOUT_NS, RoomAnnouncer, RoomFinder, pack_announcement
from party.screens import (
    BACK_HINT,
    CHOSEN_COLOUR,
    END_INPUT_DELAY_NS,
    FIND_TITLE,
    HOST_TITLE,
    MAX_ADDRESSES_SHOWN,
    MAX_ROOMS_SHOWN,
    MENU_BACKGROUND,
    MINIGAME_NAMES,
    WAITING,
    FindRoomScreen,
    HostRoomScreen,
    MainMenuScreen,
    MatchOverScreen,
    MenuItem,
    MenuScreen,
    PauseScreen,
    PlayingScreen,
    Screen,
    render_panels,
)
from tests.doubles import FakeSocket, won_at_once

SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_PORT: int = 61000  # whatever port a host's announcements leave from
MATCH_COLOUR: tuple[int, int, int] = (40, 160, 90)  # what the stand-in for the match paints
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour


class _SpyKeyboard(KeyboardController):
    """The keyboard controller, noting every key it is given."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed: list[int] = []

    def press(self, key: int) -> None:
        self.pressed.append(key)
        super().press(key)


class _Painted(Screen):
    """A stand-in for the match under a menu: it paints the whole surface one colour."""

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(MATCH_COLOUR)


def _hockey(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def _loop(playing: PlayingScreen[HockeyState]) -> GameLoop[HockeyState]:
    loop = playing.match
    if loop is None:
        raise AssertionError("no match")
    return loop


def _pixels(surface: pygame.Surface, colour: tuple[int, int, int]) -> pygame.mask.Mask:
    return pygame.mask.from_threshold(surface, colour, EXACT)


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
        first = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(first and second)
        self.assertGreater(second[0].top, first[0].top)  # the colour went down with the choice

    def test_the_choice_shows_without_colour_too(self) -> None:
        """The marker goes with the choice, so with the colours taken away the two menus still
        differ. A pixel of text, whatever its colour, is never exactly the backdrop's colour."""
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = _pixels(surface, BACKDROP_COLOUR)  # where nothing is written
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, BACKDROP_COLOUR)
        self.assertLess(first.overlap_area(second, (0, 0)), first.count())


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


class PlayingScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.keyboard: _SpyKeyboard = _SpyKeyboard()
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            self.keyboard, _hockey, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.playing.new_match()
        self.playing.enter()

    def _left_x(self) -> float:
        return _loop(self.playing).current.paddles[0].x

    def test_esc_goes_back_and_never_reaches_the_keyboard(self) -> None:
        self.assertIs(self.playing.key_down(BACK_KEY), FlowEvent.BACK)
        self.playing.key_down(pygame.K_d)
        self.assertEqual(self.keyboard.pressed, [pygame.K_d])  # D got there, Esc did not

    def test_the_other_keys_go_to_the_keyboard(self) -> None:
        start = self._left_x()
        self.assertIsNone(self.playing.key_down(pygame.K_d))
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_leaving_stops_the_clock_and_lets_go_of_the_keys(self) -> None:
        self.playing.key_down(pygame.K_d)
        self.playing.update(TICK_NS)
        moved_to = self._left_x()
        self.playing.exit()
        self.assertTrue(_loop(self.playing).paused)
        self.playing.enter()  # back from the pause, with no key down
        self.playing.update(TICK_NS)
        self.assertEqual(self._left_x(), moved_to)

    def test_a_movement_key_down_on_coming_back_moves_at_once(self) -> None:
        self.playing.exit()
        self.down.add(pygame.K_d)  # pressed while the pause was on
        start = self._left_x()
        self.playing.enter()
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_a_match_being_played_goes_on(self) -> None:
        self.assertIsNone(self.playing.update(TICK_NS))

    def test_a_match_that_is_won_ends(self) -> None:
        playing = PlayingScreen(KeyboardController(), won_at_once, HockeyRenderer(), Hud(), self.down.__contains__)
        playing.new_match()
        playing.enter()
        self.assertIs(playing.update(TICK_NS), FlowEvent.MATCH_ENDED)

    def test_a_new_match_starts_from_the_first_tick(self) -> None:
        self.playing.update(TICK_NS)
        self.playing.exit()
        self.playing.new_match()
        self.playing.enter()
        self.assertEqual(_loop(self.playing).current.tick, 0)
        self.assertFalse(_loop(self.playing).paused)

    def test_there_is_no_playing_without_a_match(self) -> None:
        playing = PlayingScreen(KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.down.__contains__)
        with self.assertRaises(RuntimeError):
            playing.enter()


class PauseScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pause: PauseScreen = PauseScreen(_Painted())
        self.pause.enter()

    def test_continue_main_menu_and_quit_in_that_order(self) -> None:
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.RESUME)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.pause.key_down(BACK_KEY), FlowEvent.BACK)

    def test_the_stopped_match_shows_darker_under_it(self) -> None:
        surface = pygame.Surface(SIZE)
        self.pause.draw(surface)
        corner = surface.get_at((0, 0))  # far from the menu's panel
        self.assertLess(sum(corner[:3]), sum(MATCH_COLOUR))
        self.assertGreater(corner.g, 0)  # darkened, not hidden


class MatchOverScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rematches: list[bool] = []
        self.end: MatchOverScreen = MatchOverScreen(_Painted(), lambda: self.rematches.append(True))
        self.end.enter()

    def test_the_keys_are_ignored_for_a_moment(self) -> None:
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.end.key_down(BACK_KEY))
        self.assertEqual(self.rematches, [])

    def test_then_enter_asks_for_a_rematch(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.rematches, [True])

    def test_the_main_menu_is_the_other_option_and_esc_goes_back(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(BACK_KEY), FlowEvent.BACK)
        self.end.key_down(pygame.K_DOWN)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)

    def test_each_end_waits_again(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.end.exit()
        self.end.enter()
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))

    def test_the_options_show_only_when_they_take_keys(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)
        self.assertEqual(surface.get_at((0, 0))[:3], MATCH_COLOUR)  # the match's last frame, as it was
        self.end.update(1)
        self.end.draw(surface)
        self.assertGreater(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_options_go_under_the_centre_where_the_result_is(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS)
        self.end.draw(surface)
        rects = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertGreater(min(rect.top for rect in rects), SIZE[1] / 2)


def _no_network() -> RoomAnnouncer:
    raise OSError("no network")


def _fits(surface: pygame.Surface) -> bool:
    """Whether the panel, which is centred, left the edges of the window alone."""
    width, height = surface.get_size()
    edges = ((0, height // 2), (width - 1, height // 2), (width // 2, 0), (width // 2, height - 1))
    return all(surface.get_at(point)[:3] == MENU_BACKGROUND for point in edges)


def _window_with(title: str, lines: Sequence[str]) -> bytes:
    """The pixels of a window where a room screen shows these lines, above the way out."""
    surface = pygame.Surface(SIZE)
    surface.fill(MENU_BACKGROUND)
    panel = render_panels(title, (*lines, BACK_HINT), choosable=False)[0]
    surface.blit(panel, ((SIZE[0] - panel.get_width()) / 2, (SIZE[1] - panel.get_height()) / 2))
    return pygame.image.tobytes(surface, "RGB")


class MinigameNamesTest(unittest.TestCase):
    def test_every_minigame_has_a_name_to_show(self) -> None:
        """A room of a minigame with no name would crash the list of whoever is looking."""
        self.assertEqual(set(MINIGAME_NAMES), set(MinigameId))


class HostRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.addresses: tuple[str, ...] = (LOCAL_IP,)
        self.host: HostRoomScreen = HostRoomScreen(self._announcer)

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], self.addresses)

    def test_the_network_is_open_only_while_the_screen_is_on(self) -> None:
        self.assertIsNone(self.host.network)
        self.host.enter()
        self.assertIsNotNone(self.host.network)
        self.host.exit()
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)

    def test_it_announces_on_the_frames(self) -> None:
        self.host.enter()
        self.host.update(TICK_NS)
        self.assertEqual(len(self.sockets[0].sent), 1)

    def test_esc_goes_back_and_no_other_key_does_anything(self) -> None:
        self.host.enter()
        self.assertIs(self.host.key_down(BACK_KEY), FlowEvent.BACK)
        for key in (pygame.K_RETURN, pygame.K_DOWN, pygame.K_d):
            self.assertIsNone(self.host.key_down(key))

    def test_with_no_network_it_still_draws_and_goes_back(self) -> None:
        host = HostRoomScreen(_no_network)
        host.enter()
        self.assertIsNone(host.network)
        host.update(TICK_NS)
        host.draw(pygame.Surface(SIZE))
        self.assertIs(host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_network_that_fails_later_is_closed(self) -> None:
        self.host.enter()
        self.sockets[0].down.add(LOCAL_IP)
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)

    def test_no_line_takes_the_chosen_colour(self) -> None:
        """No option, so nothing looks chosen: the marker would promise that Enter does something."""
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_it_shows_the_minigame_and_the_first_three_ips_of_this_pc(self) -> None:
        self.addresses = tuple(f"10.0.0.{n}" for n in range(1, 6))
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        lines = ("Hóquei", WAITING, "Este PC: 10.0.0.1", "Este PC: 10.0.0.2", "Este PC: 10.0.0.3")
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(HOST_TITLE, lines))

    def test_the_most_addresses_shown_fit_the_window(self) -> None:
        self.addresses = tuple(f"255.255.255.{25 + n}" for n in range(MAX_ADDRESSES_SHOWN + 5))
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        self.assertTrue(_fits(surface))


class FindRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.find: FindRoomScreen = FindRoomScreen(self._finder)
        self.find.enter()

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def _announce(self, ip: str) -> None:
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (ip, HOST_PORT)))

    def _drawn(self) -> bytes:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        return pygame.image.tobytes(surface, "RGB")

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = self._drawn()
        self.find.update(TICK_NS)
        self.assertEqual(self._drawn(), before)

    def test_a_room_heard_shows_on_the_next_draw(self) -> None:
        before = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.assertNotEqual(self._drawn(), before)

    def test_a_room_that_goes_silent_leaves_the_screen(self) -> None:
        empty = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.find.update(ROOM_TIMEOUT_NS)
        self.assertEqual(self._drawn(), empty)

    def test_each_room_shows_its_minigame_and_ip_and_the_rest_are_counted(self) -> None:
        for n in range(1, 10):
            self._announce(f"10.0.0.{n}")
        self.find.update(TICK_NS)
        lines = [f"Hóquei · 10.0.0.{n}" for n in range(1, 7)] + ["e mais 3"]
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, lines))

    def test_more_rooms_than_shown_still_fit_the_window(self) -> None:
        for n in range(MAX_ROOMS_SHOWN + 10):
            self._announce(f"255.255.255.{25 + n}")
        self.find.update(TICK_NS)
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertTrue(_fits(surface))
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)  # joining a room comes with #19


if __name__ == "__main__":
    unittest.main()
