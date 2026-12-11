import unittest
from collections.abc import Callable, Sequence
from dataclasses import dataclass, fields, replace
from unittest import mock

import pygame

from party.core.events import MATCH_OVER
from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import TICK_NS
from party.core.services import Sound
from party.core.state import Outcome
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState
from party.net.lobby import LobbyEvent
from party.net.remote_match import GUEST_SEAT, HOST_SEAT
from party.net.session import RoomSession
from party.screens.match import END_INPUT_DELAY_NS, END_MENU_OFFSET
from party.screens.menu_panel import MenuPanel
from party.screens.room_match import (
    COUNTS_CORNER,
    COUNTS_SIZE,
    PlayoutCountsPanel,
    RoomMatchOverScreen,
    RoomMatchScreen,
    RoomMenuScreen,
    playout_lines,
)
from party.screens.screen import Screen
from party.screens.texts import (
    LEAVE_ROOM,
    LOBBY_HINT,
    OTHER_READY,
    OTHER_WAITING,
    ROOM_END_OPTIONS,
    ROOM_MENU_TITLE,
    YOU_READY,
)
from tests.doubles import EventQueue, FakeRoomNetwork, RecordingSounds
from tests.screen_doubles import (
    FIRST_NUMBER,
    HOST_IP,
    INITIAL,
    OTHER_FIRST_NUMBER,
    SIZE,
    SpyHud,
    SpyKeyboard,
    StubMatch,
    StubMatches,
    colour_mask,
    draw_panel_at,
    drawn_pixels,
    goal_event,
    lobby_of,
    make_room_screen,
    never_down,
    posted_types,
    record_sounds,
    room_session,
)


class _LifeKeyboard(SpyKeyboard):
    """The keyboard controller, noting also when it lets go of every key and takes those held down."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str] = []

    def let_go(self) -> None:
        self.calls.append("let_go")
        super().let_go()

    def hold_pressed(self, is_down: Callable[[int], bool]) -> None:
        self.calls.append("hold_pressed")
        super().hold_pressed(is_down)


class _SpyHuds:
    """Makes a room screen's HUDs, one per side, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[SpyHud] = []

    def __call__(self, seat: int) -> SpyHud:
        self.made.append(SpyHud(seat))
        return self.made[-1]

    def heard(self) -> dict[int | None, int]:
        """How many goals the HUD of each side heard."""
        return {hud.seat: len(hud.goals) for hud in self.made}


def _over_match(under: Screen, lines: Sequence[str], choices: int = 0, chosen: int = 0) -> bytes:
    """The pixels of the end of a room's match: its last frame, and these lines under the centre.
    With `choices`, the first that many lines can be chosen, and the one at `chosen` is."""
    surface = pygame.Surface(SIZE)
    under.draw(surface)
    panel = MenuPanel(None, lines, choices)
    panel.choose(chosen)
    draw_panel_at(surface, panel, min(SIZE[1] // 2 + END_MENU_OFFSET, SIZE[1] - panel.node.size[1]))
    return pygame.image.tobytes(surface, "RGB")


class _TwoPCsInARoom(unittest.TestCase):
    """Two PCs in the same room, joined, each with the screen of the room's match and matches that
    need no network: `host` and `guest` are their rooms."""

    def setUp(self) -> None:
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()
        self.host_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = room_session(self.guest_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = room_session(self.host_net)
        self.guest.join(HOST_IP)
        self.host.host(self.guest_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest_keyboard: _LifeKeyboard = _LifeKeyboard()
        self.host_matches: StubMatches = StubMatches()
        self.guest_matches: StubMatches = StubMatches()
        self.host_queue: EventQueue = EventQueue()
        self.guest_queue: EventQueue = EventQueue()
        self.guest_huds: _SpyHuds = _SpyHuds()
        self.host_room: RoomMatchScreen[HockeyState] = make_room_screen(
            self.host, self.host_matches, events=self.host_queue.events
        )
        self.guest_room: RoomMatchScreen[HockeyState] = make_room_screen(
            self.guest, self.guest_matches, self.guest_keyboard, self.guest_queue.events, self.guest_huds
        )

    def _both_say_yes(self) -> None:
        """The guest first, then the host, whose yes starts the match in both lobbies."""
        self.guest.ready()
        self.host.update(TICK_NS)
        self.host.ready()
        self.guest.update(TICK_NS)

    def _start(self) -> tuple[StubMatch, StubMatch]:
        """Both say yes, and each screen makes its match and is entered; returns the host's and the
        guest's."""
        self._both_say_yes()
        for room in (self.host_room, self.guest_room):
            room.follow_lobby()
            room.enter()
        return self.host_matches.made[-1], self.guest_matches.made[-1]


class RoomMatchScreenTest(_TwoPCsInARoom):
    def test_it_makes_the_match_the_lobby_started_once_with_this_pcs_side(self) -> None:
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self._both_say_yes()
        self.assertTrue(self.host_room.start_pending())
        self.assertTrue(self.host_room.follow_lobby())
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self.assertTrue(self.guest_room.follow_lobby())
        self.assertEqual([(match.number, match.hosting) for match in self.host_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.guest_matches.made], [(FIRST_NUMBER, False)])

    def test_there_is_no_match_before_the_lobby_starts_one(self) -> None:
        with self.assertRaises(RuntimeError):
            self.host_room.update(TICK_NS)

    def test_esc_goes_back_and_the_other_keys_go_to_the_keyboard(self) -> None:
        self._start()
        self.assertIs(self.guest_room.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest_room.key_down(pygame.K_d))
        self.assertEqual(self.guest_keyboard.pressed, [pygame.K_d])

    def test_only_esc_makes_an_interface_sound(self) -> None:
        self._start()
        audio = record_sounds(self)
        self.guest_room.key_down(pygame.K_d)
        self.guest_room.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_BACK])

    def test_leaving_lets_go_of_the_keys_and_coming_back_takes_those_held_down(self) -> None:
        self._start()
        self.guest_room.exit()
        self.guest_room.enter()
        self.assertEqual(self.guest_keyboard.calls, ["hold_pressed", "let_go", "hold_pressed"])

    def test_each_frame_runs_the_match_which_never_stops(self) -> None:
        host_match, _ = self._start()
        self.assertIsNone(self.host_room.update(TICK_NS))
        self.host_room.exit()  # to the menu over it: nothing stops
        self.host_room.update(TICK_NS)
        self.assertEqual(host_match.frames, [TICK_NS, TICK_NS])

    def test_the_end_of_the_match_ends_the_screen(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.assertIsNone(self.guest_room.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        self.guest_room.update(TICK_NS)  # the host keeps sending the last state
        self.assertEqual(posted_types(self.guest_queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.guest_room.update(TICK_NS)
        self._both_say_yes()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.guest_matches.made[-1].current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.guest_room.update(TICK_NS)
        self.assertEqual(posted_types(self.guest_queue), [MATCH_OVER, MATCH_OVER])

    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame_menu_or_not(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        room = RoomMatchScreen(
            self.guest, KeyboardController(), self.guest_matches, HockeyRenderer(), EventQueue().events,
            never_down, Hud, sounds,
        )
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.assertEqual(sounds.started, [INITIAL])
        match = self.guest_matches.made[-1]
        match.frame_states = [replace(INITIAL, tick=1), replace(INITIAL, tick=2)]
        room.update(TICK_NS)
        room.exit()  # to the menu over it: the match goes on, and so do its sounds
        match.frame_states = [replace(INITIAL, tick=3)]
        room.update(TICK_NS)
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2], [3]])

    def test_a_goal_reaches_the_hud_of_this_pcs_side_while_the_match_is_on_screen(self) -> None:
        self._start()
        self.guest_queue.events.publish(goal_event(GUEST_SEAT))
        self.guest_queue.deliver()
        self.guest_room.exit()  # to the menu over it: the match goes on, and its HUD stops hearing
        self.guest_queue.events.publish(goal_event(HOST_SEAT))
        self.guest_queue.deliver()
        self.assertEqual(self.guest_huds.heard(), {HOST_SEAT: 0, GUEST_SEAT: 1})

    def test_on_the_host_a_goal_reaches_the_hud_of_the_hosts_side(self) -> None:
        huds = _SpyHuds()
        room = make_room_screen(self.host, StubMatches(), events=self.host_queue.events, make_hud=huds)
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.host_queue.events.publish(goal_event(GUEST_SEAT))
        self.host_queue.deliver()
        self.assertEqual(huds.heard(), {HOST_SEAT: 1, GUEST_SEAT: 0})

    def test_a_room_that_falls_publishes_nothing_of_its_last_frame(self) -> None:
        """Silence is looked at before what changed: no goal nor end of a match that will not show."""
        host_match, _ = self._start()
        host_match.current = replace(INITIAL, score=(1, 0), outcome=Outcome.SEAT_0_WON)
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertEqual(posted_types(self.host_queue), [])

    def test_silence_ends_the_room_as_a_fall_on_both_pcs(self) -> None:
        host_match, _ = self._start()
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.host.ended, LobbyEvent.CONNECTION_LOST)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.CONNECTION_LOST)  # not that the host's player left

    def test_the_other_player_leaving_ends_the_room(self) -> None:
        self._start()
        self.guest.leave()
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.host.ended, LobbyEvent.OTHER_LEFT)

    def test_a_rematch_the_lobby_starts_makes_a_new_match_on_both_pcs(self) -> None:
        self._start()
        self._both_say_yes()  # at the end, the two say yes again
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.host_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])

    def test_the_hud_says_which_side_is_this_pcs(self) -> None:
        self._start()  # both matches show the same state: only the word under one number moves
        for room, seat in ((self.host_room, HOST_SEAT), (self.guest_room, GUEST_SEAT)):
            surface = pygame.Surface(SIZE)
            HockeyRenderer().draw(surface, INITIAL, INITIAL, 0.0)
            Hud(seat).draw(surface, INITIAL)
            self.assertEqual(drawn_pixels(room), pygame.image.tobytes(surface, "RGB"), seat)

    def test_a_start_in_a_room_that_then_ended_is_not_followed(self) -> None:
        self._both_say_yes()  # the host's yes started the match inside its lobby
        self.guest.leave()
        self.host.update(TICK_NS)  # the Leave: the room ended before the screen made the match
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())

    def test_a_match_in_another_room_with_the_same_number_is_a_new_one(self) -> None:
        """The game draws each PC's first number at random, so two rooms in a row may share one."""
        self._start()  # the match numbered FIRST_NUMBER, in the host's room
        self.guest.leave()
        other_host = room_session(FakeRoomNetwork())  # its first number is FIRST_NUMBER too
        self.guest.join(HOST_IP)
        other_host.host(self.guest_net.far_ends[-1])
        self.guest.update(TICK_NS)
        other_host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest.ready()
        other_host.update(TICK_NS)
        other_host.ready()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER])


@dataclass
class _Counts:
    """A guest's playout counters, as a test sets them."""

    holds: int = 2
    waits: int = 0
    skips: int = 1
    late: int = 3
    opening_holds: int = 1
    opening_held_ticks: int = 42


class PlayoutCountsPanelTest(unittest.TestCase):
    def test_the_lines_say_each_counter_then_the_first_second(self) -> None:
        self.assertEqual(
            playout_lines(_Counts()), ("holds 2   waits 0   skips 1   late 3", "1.º segundo: 1 holds, 42 ticks parado")
        )

    def test_the_text_is_rendered_again_only_when_a_number_changes(self) -> None:
        pygame.font.init()
        font = mock.Mock(wraps=pygame.font.Font(None, COUNTS_SIZE))
        panel = PlayoutCountsPanel(font)
        surface = pygame.Surface(SIZE)
        counts = _Counts()
        panel.draw(surface, counts)
        panel.draw(surface, counts)
        self.assertEqual(font.render.call_count, 2)  # its two lines, once
        for field in fields(counts):
            with self.subTest(counter=field.name):
                setattr(counts, field.name, getattr(counts, field.name) + 1)
                rendered = font.render.call_count
                panel.draw(surface, counts)
                panel.draw(surface, counts)
                self.assertEqual(font.render.call_count, rendered + 2)

    def test_after_a_change_it_shows_the_new_numbers(self) -> None:
        panel = PlayoutCountsPanel()
        counts = _Counts()
        panel.draw(pygame.Surface(SIZE), counts)
        for field in fields(counts):
            with self.subTest(counter=field.name):
                setattr(counts, field.name, getattr(counts, field.name) + 1)
                shown, fresh = pygame.Surface(SIZE), pygame.Surface(SIZE)
                panel.draw(shown, counts)
                PlayoutCountsPanel().draw(fresh, counts)  # a panel that never showed the old numbers
                self.assertEqual(pygame.image.tobytes(shown, "RGB"), pygame.image.tobytes(fresh, "RGB"))


class RoomMatchCountsTest(_TwoPCsInARoom):
    """The guest's playout counters on its match's screen, with F3 (#145)."""

    def _room(self, session: RoomSession, debug: bool, counts: _Counts | None) -> RoomMatchScreen[HockeyState]:
        """The screen of this PC's match, already made, with F3 on or off; `counts` are its match's counters."""
        matches = StubMatches()
        room = RoomMatchScreen(
            session, KeyboardController(), matches, HockeyRenderer(), EventQueue().events, never_down, Hud,
            debug_on=lambda: debug,
        )
        room.follow_lobby()
        matches.made[-1].counters = counts
        return room

    def _match_alone(self, seat: int) -> pygame.Surface:
        """The match and the HUD of that seat's side, with nothing over them."""
        surface = pygame.Surface(SIZE)
        HockeyRenderer().draw(surface, INITIAL, INITIAL, 0.0)
        Hud(seat).draw(surface, INITIAL)
        return surface

    def test_with_f3_the_guests_match_shows_its_counters_in_the_corner(self) -> None:
        self._both_say_yes()
        counts = _Counts()
        shown = pygame.Surface(SIZE)
        self._room(self.guest, True, counts).draw(shown)
        expected = self._match_alone(GUEST_SEAT)
        PlayoutCountsPanel().draw(expected, counts)
        self.assertEqual(pygame.image.tobytes(shown, "RGB"), pygame.image.tobytes(expected, "RGB"))
        self.assertEqual(tuple(shown.get_at(COUNTS_CORNER))[:3], BACKDROP_COLOUR)

    def test_nothing_more_on_the_host_with_f3_nor_on_the_guest_without_it(self) -> None:
        self._both_say_yes()
        for room, seat in (
            (self._room(self.host, True, None), HOST_SEAT), (self._room(self.guest, False, _Counts()), GUEST_SEAT),
        ):
            with self.subTest(seat=seat):
                self.assertEqual(drawn_pixels(room), pygame.image.tobytes(self._match_alone(seat), "RGB"))


class RoomMenuScreenTest(_TwoPCsInARoom):
    def setUp(self) -> None:
        super().setUp()
        self.host_match, _ = self._start()
        self.menu: RoomMenuScreen = RoomMenuScreen(self.host_room, self.host)
        self.menu.enter()

    def test_continue_comes_first_and_esc_goes_back_to_the_match(self) -> None:
        self.assertEqual([item.label for item in self.menu.items], ["Continuar", LEAVE_ROOM])
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.RESUME)

    def test_leaving_the_room_tells_the_other_side(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.LEAVE)
        self.assertIsNone(self.host.lobby)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.OTHER_LEFT)

    def test_the_match_goes_on_under_it_to_its_end(self) -> None:
        self.assertIsNone(self.menu.update(TICK_NS))
        self.assertEqual(self.host_match.frames, [TICK_NS])
        self.host_match.current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.assertIsNone(self.menu.update(TICK_NS))  # the end goes out as an event: the flow hears it
        self.assertEqual(posted_types(self.host_queue), [MATCH_OVER])

    def test_the_title_says_the_match_goes_on_and_the_match_is_not_darkened(self) -> None:
        surface = pygame.Surface(SIZE)
        self.host_room.draw(surface)
        panel = MenuPanel(ROOM_MENU_TITLE, ("Continuar", LEAVE_ROOM))
        draw_panel_at(surface, panel, (SIZE[1] - panel.node.size[1]) // 2)
        self.assertEqual(drawn_pixels(self.menu), pygame.image.tobytes(surface, "RGB"))


class RoomMatchOverScreenTest(_TwoPCsInARoom):
    def setUp(self) -> None:
        super().setUp()
        self.host_match, self.guest_match = self._start()
        for match in (self.host_match, self.guest_match):
            match.current = replace(INITIAL, score=(5, 3), outcome=Outcome.SEAT_0_WON)
        self.host_end: RoomMatchOverScreen = RoomMatchOverScreen(self.host_room, self.host)
        self.guest_end: RoomMatchOverScreen = RoomMatchOverScreen(self.guest_room, self.guest)
        for end in (self.host_end, self.guest_end):
            end.enter()

    def _options(self, other: str, chosen: int = 0) -> bytes:
        return _over_match(self.host_room, (*ROOM_END_OPTIONS, other), len(ROOM_END_OPTIONS), chosen)

    def test_the_keys_are_ignored_for_a_moment_and_the_result_shows_alone(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.host_end.key_down(BACK_KEY))
        self.assertIsNotNone(self.host.lobby)  # Esc did not leave the room
        self.assertEqual(drawn_pixels(self.host_end), drawn_pixels(self.host_room))

    def test_then_rematch_comes_first_with_the_other_players_answer_under_the_options(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertEqual(drawn_pixels(self.host_end), self._options(OTHER_WAITING))
        self.host_end.key_down(pygame.K_DOWN)
        self.assertEqual(drawn_pixels(self.host_end), self._options(OTHER_WAITING, chosen=1))

    def test_the_yes_waits_for_the_other_player_with_only_esc_to_leave(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.guest_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertTrue(lobby_of(self.guest).local_ready)
        self.assertIsNone(self.guest_end.key_down(pygame.K_DOWN))
        self.assertIsNone(self.guest_end.key_down(pygame.K_RETURN))  # a second Enter does not leave the room
        self.assertIsNotNone(self.guest.lobby)
        lines = (YOU_READY, OTHER_WAITING, LOBBY_HINT)
        self.assertEqual(drawn_pixels(self.guest_end), _over_match(self.guest_room, lines))
        self.assertIs(self.guest_end.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)

    def test_after_the_yes_only_esc_sounds_as_only_esc_does_anything(self) -> None:
        audio = record_sounds(self)
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_DOWN)
        self.guest_end.key_down(pygame.K_UP)
        self.guest_end.key_down(pygame.K_RETURN)  # the yes
        self.guest_end.key_down(pygame.K_DOWN)
        self.guest_end.key_down(pygame.K_RETURN)
        self.guest_end.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_the_other_players_yes_shows_before_this_one(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(END_INPUT_DELAY_NS)  # reads the guest's yes
        self.assertEqual(drawn_pixels(self.host_end), self._options(OTHER_READY))

    def test_the_same_end_draws_new_lines_when_a_yes_comes(self) -> None:
        """The panels are made once and kept; a yes must make them again on the screen that shows."""
        for end in (self.host_end, self.guest_end):
            end.update(END_INPUT_DELAY_NS)
            drawn_pixels(end)  # the lines with no yes, kept for the frames that follow
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(TICK_NS)  # reads the guest's yes
        self.assertEqual(drawn_pixels(self.host_end), self._options(OTHER_READY))
        self.assertEqual(drawn_pixels(self.guest_end), _over_match(self.guest_room, (YOU_READY, OTHER_WAITING, LOBBY_HINT)))

    def test_with_both_yeses_the_rematch_starts_on_both_and_a_second_enter_is_no_yes(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)  # starts it inside `ready`
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))  # same frame: it would be a yes to the next
        self.assertFalse(lobby_of(self.host).local_ready)
        self.assertIs(self.host_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.guest_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.host_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])

    def test_leaving_the_room_is_the_other_option_and_the_other_side_is_told(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.host_end.key_down(pygame.K_DOWN)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.LEAVE)
        self.assertIsNone(self.host.lobby)
        self.assertIs(self.guest_end.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.OTHER_LEFT)

    def test_the_match_goes_on_under_it(self) -> None:
        frames = len(self.host_match.frames)
        self.host_end.update(TICK_NS)
        self.assertEqual(len(self.host_match.frames), frames + 1)

    def test_each_end_waits_again_and_offers_the_rematch_first(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.host_end.key_down(pygame.K_DOWN)
        self.host_end.exit()
        self.host_end.enter()
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)

    def test_the_lines_go_under_the_result_without_covering_it_or_leaving_the_window(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.host_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)  # the guest's lines after its yes; the host's before
        for end in (self.host_end, self.guest_end):
            surface = pygame.Surface(SIZE)
            end.draw(surface)
            # The HUD's result and the end's lines are each on a dark backdrop: the two big ones.
            backdrops = [rect for rect in colour_mask(surface, BACKDROP_COLOUR).get_bounding_rects() if rect.width > 100]
            result, lines = sorted(backdrops, key=lambda rect: rect.top)
            self.assertGreaterEqual(lines.top, result.bottom)
            self.assertLessEqual(lines.bottom, SIZE[1])


if __name__ == "__main__":
    unittest.main()
