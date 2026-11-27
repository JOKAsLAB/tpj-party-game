import unittest
from collections.abc import Callable

import pygame

from party.app import build_flow, handle_event, hockey_against_ai, switch_debug, update_screen
from party.core.flow import Flow, ScreenId, next_screen
from party.core.hud import Hud
from party.core.keyboard import BACK_KEY, DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_NS, GameLoop
from party.core.state import MinigameId
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState
from party.net.rooms import Room, RoomAnnouncer, RoomFinder, pack_announcement
from party.screens import END_INPUT_DELAY_NS, FindRoomScreen, MenuScreen, PlayingScreen, Screen
from tests.doubles import FakeSocket, won_at_once

LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_IP: str = "192.168.1.50"  # the other PC, which made a room
HOST_PORT: int = 61000  # whatever port the host's announcements leave from
FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WINDOW_CLOSED: pygame.event.Event = pygame.event.Event(pygame.QUIT)
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _tap(flow: Flow[Screen], key: int) -> None:
    handle_event(_key(pygame.KEYDOWN, key), flow)
    handle_event(_key(pygame.KEYUP, key), flow)


class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.sockets: list[FakeSocket] = []  # every socket the room screens opened, in order
        self._assemble(hockey_against_ai)

    def _assemble(self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]]) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes."""
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            KeyboardController(), make_match, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(self.playing, self._announcer, self._finder)

    def _announcer(self) -> RoomAnnouncer:
        """The host's network, on a socket that never touches the real one."""
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], (LOCAL_IP,))

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def _choose_mode(self, option: int) -> None:
        """From the main menu to the mode, then the option that many lines down."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_RETURN)  # Hóquei
        for _ in range(option):
            _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)

    def _match(self) -> GameLoop[HockeyState]:
        loop = self.playing.match
        if loop is None:
            raise AssertionError("no match")
        return loop

    def _start_match(self) -> GameLoop[HockeyState]:
        for _ in range(3):  # Jogar, Hóquei, Contra a IA
            _tap(self.flow, pygame.K_RETURN)
        return self._match()

    def _tick(self, ticks: int = 1) -> None:
        """Frames of one tick each, through the window loop's own step."""
        for _ in range(ticks):
            update_screen(self.flow, TICK_NS)

    def test_the_game_opens_on_the_main_menu_with_no_match(self) -> None:
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
        self.assertIsNone(self.playing.match)

    def test_three_enters_start_the_hockey_against_the_ai(self) -> None:
        loop = self._start_match()
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertEqual(loop.current.tick, 0)

    def test_closing_the_window_quits_from_the_menu(self) -> None:
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_closing_the_window_quits_from_a_match(self) -> None:
        self._start_match()
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop = self._start_match()
        start = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        self.assertGreater(loop.current.paddles[0].x, start)

    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYUP, pygame.K_d), self.flow)
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop = self._start_match()
        left_start, right_start = loop.current.paddles[0].x, loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick(WATCHED_TICKS)
        self.assertGreater(loop.current.paddles[0].x, left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck

    def test_esc_pauses_a_match_and_esc_again_resumes_it(self) -> None:
        loop = self._start_match()
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)  # the clock stopped
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertFalse(loop.paused)

    def test_losing_focus_in_a_match_opens_the_pause_and_coming_back_keeps_it(self) -> None:
        loop = self._start_match()
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        handle_event(FOCUS_GAINED, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)  # the player chooses when to go on
        self.assertTrue(loop.paused)

    def test_losing_focus_on_a_menu_changes_nothing(self) -> None:
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """The key goes up in another window, so its release never arrives; the Neutral stops it."""
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(FOCUS_LOST, self.flow)
        handle_event(FOCUS_GAINED, self.flow)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_pause_leads_back_to_the_main_menu(self) -> None:
        self._start_match()
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)  # Menu principal
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_match_played_to_the_end_offers_a_rematch_that_starts_another(self) -> None:
        self._assemble(won_at_once)  # the left seat wins on the first tick
        old = self._start_match()
        self._tick()
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)
        update_screen(self.flow, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by
        _tap(self.flow, pygame.K_RETURN)  # Revanche
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsNot(self._match(), old)
        self.assertEqual(self._match().current.tick, 0)

    def test_against_the_ai_stays_the_first_mode_so_three_enters_still_play(self) -> None:
        """The smoke test goes into a match with three Enters (README, how to run)."""
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])

    def test_making_a_room_announces_it_until_esc_goes_back_to_the_mode(self) -> None:
        self._choose_mode(1)  # Criar sala
        self.assertIs(self.flow.current, ScreenId.HOST_ROOM)
        update_screen(self.flow, TICK_NS)
        self.assertEqual(len(self.sockets[0].sent), 1)  # announced on the first frame
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.CHOOSE_MODE)
        self.assertTrue(self.sockets[0].closed)

    def test_finding_rooms_lists_the_one_announced(self) -> None:
        self._choose_mode(2)  # Procurar sala
        self.assertIs(self.flow.current, ScreenId.FIND_ROOM)
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        update_screen(self.flow, TICK_NS)
        screen = self.flow.screens[ScreenId.FIND_ROOM]
        if not isinstance(screen, FindRoomScreen) or screen.network is None:
            raise AssertionError("no room finder open")
        self.assertEqual(screen.network.rooms, (Room(HOST_IP, MinigameId.HOCKEY),))

    def test_closing_the_window_on_a_room_screen_closes_its_socket(self) -> None:
        self._choose_mode(2)
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
        self.assertTrue(self.sockets[0].closed)

    def test_each_visit_to_a_room_screen_opens_a_new_socket(self) -> None:
        self._choose_mode(1)
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Criar sala again
        self.assertEqual(len(self.sockets), 2)
        self.assertEqual([sock.closed for sock in self.sockets], [True, False])

    def test_no_option_of_any_menu_is_a_dead_end(self) -> None:
        """An option with no rule would run its action and leave the player where they were."""
        for screen_id, screen in self.flow.screens.items():
            if isinstance(screen, MenuScreen):
                for item in screen.items:
                    self.assertIsNot(next_screen(screen_id, item.event), screen_id, (screen_id, item.label))


class SwitchDebugTest(unittest.TestCase):
    def test_f3_switches_the_debug_drawing_as_it_goes_down(self) -> None:
        renderer = HockeyRenderer()
        self.assertFalse(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer))
        self.assertTrue(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYUP, DEBUG_KEY), renderer))  # taken, so it never reaches the flow
        self.assertTrue(renderer.debug)  # but going up switches nothing
        switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer)
        self.assertFalse(renderer.debug)

    def test_every_other_event_goes_on_to_the_flow(self) -> None:
        renderer = HockeyRenderer()
        events = {
            "enter": _key(pygame.KEYDOWN, pygame.K_RETURN),
            "esc going up": _key(pygame.KEYUP, BACK_KEY),
            "window closed": WINDOW_CLOSED,
            "focus lost": FOCUS_LOST,
        }
        for name, event in events.items():
            with self.subTest(name):
                self.assertFalse(switch_debug(event, renderer))
        self.assertFalse(renderer.debug)


if __name__ == "__main__":
    unittest.main()
