import unittest
from collections.abc import Sequence

import pygame

from party.core.flow import FlowEvent
from party.core.keyboard import BACK_KEY
from party.core.loop import TICK_NS
from party.core.services import Sound
from party.core.state import MinigameId
from party.net.lobby import JOIN_TIMEOUT_NS, Ready, Welcome
from party.net.rooms import ROOM_TIMEOUT_NS, RoomAnnouncer, RoomFinder, pack_announcement
from party.net.session import RoomSession
from party.screens.menu_panel import CHOSEN_COLOUR, MenuPanel
from party.screens.rooms import (
    MAX_ADDRESSES_SHOWN,
    MAX_ROOMS_SHOWN,
    FindRoomScreen,
    HostRoomScreen,
    JoiningScreen,
    LobbyScreen,
)
from party.screens.screen import MENU_BACKGROUND
from party.screens.texts import (
    BACK_HINT,
    CONNECTION_LOST,
    FIND_TITLE,
    HOST_TITLE,
    JOIN_FAILED,
    JOIN_TITLE,
    JOINING,
    LOBBY_HINT,
    LOBBY_TITLE,
    MINIGAME_NAMES,
    NO_NETWORK,
    OTHER_LEFT,
    OTHER_READY,
    OTHER_WAITING,
    ROOM_TAKEN,
    WAITING,
    YOU_READY,
    YOU_WAITING,
)
from tests.doubles import FakeRoomNetwork, FakeSocket
from tests.screen_doubles import (
    FIRST_NUMBER,
    HOST_IP,
    OTHER_FIRST_NUMBER,
    SIZE,
    StubMatches,
    colour_mask,
    draw_panel_at,
    drawn_pixels,
    lobby_of,
    make_room_screen,
    record_sounds,
    room_session,
)

LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_PORT: int = 61000  # whatever port a host's announcements leave from
HOST_UDP_PORT: int = 50300  # where a host played by the test takes datagrams; any will do
HOCKEY: str = MINIGAME_NAMES[MinigameId.HOCKEY]


def _no_network() -> RoomAnnouncer:
    raise OSError("no network")


def _fits(surface: pygame.Surface) -> bool:
    """Whether the panel, which is centred, left the edges of the window alone."""
    width, height = surface.get_size()
    edges = ((0, height // 2), (width - 1, height // 2), (width // 2, 0), (width // 2, height - 1))
    return all(surface.get_at(point)[:3] == MENU_BACKGROUND for point in edges)


def _window_with(title: str, lines: Sequence[str], hint: str = BACK_HINT, choices: int = 0, chosen: int = 0) -> bytes:
    """The pixels of a window where a panel screen shows these lines, above the way out. With
    `choices`, the first that many lines can be chosen, and the one at `chosen` is."""
    surface = pygame.Surface(SIZE)
    surface.fill(MENU_BACKGROUND)
    panel = MenuPanel(title, (*lines, hint), choices)
    panel.choose(chosen)
    draw_panel_at(surface, panel, (SIZE[1] - panel.node.size[1]) // 2)
    return pygame.image.tobytes(surface, "RGB")


class HostRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.addresses: tuple[str, ...] = (LOCAL_IP,)
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = room_session(self.net)
        self.host: HostRoomScreen = HostRoomScreen(self._announcer, self.net.listen, self.session)
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()  # the other PC's

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], self.addresses)

    def _guest_connects(self) -> RoomSession:
        """Another PC picks this room: its connection waits at the listener for the next accept."""
        guest = room_session(self.guest_net, OTHER_FIRST_NUMBER)
        guest.join(LOCAL_IP)
        self.net.listeners[-1].arrived.append(self.guest_net.far_ends[-1])
        return guest

    def test_it_listens_for_the_guest_only_while_the_screen_is_on(self) -> None:
        self.host.enter()
        self.assertEqual([listener.closed for listener in self.net.listeners], [False])
        self.host.exit()
        self.assertEqual([listener.closed for listener in self.net.listeners], [True])

    def test_a_guest_that_says_who_it_is_opens_the_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.assertIsNone(self.host.update(TICK_NS))  # accepted
        guest.update(TICK_NS)  # connected: its Join goes out
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)
        self.host.exit()  # the flow moves on to the lobby
        self.assertTrue(lobby_of(self.session).joined)  # the room goes with it
        self.assertFalse(self.net.ports[0].closed)
        self.assertTrue(self.sockets[0].closed)  # a full room is no longer announced

    def test_the_frame_of_the_accept_does_not_count_for_the_guests_deadline(self) -> None:
        """Most of that frame went by before the connection was there (the lobby's contract)."""
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(JOIN_TIMEOUT_NS)  # a frame as long as the whole deadline
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)

    def test_a_guest_that_stays_silent_is_dropped_and_the_room_takes_another(self) -> None:
        self.host.enter()
        self._guest_connects()  # its Join never goes out
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.update(JOIN_TIMEOUT_NS))
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)

    def test_a_guest_gone_in_the_frame_it_joined_does_not_open_an_empty_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)  # its Join goes out
        guest.leave()  # and it gives up before the welcome reaches it
        self.assertIsNone(self.host.update(TICK_NS))
        self.assertIsNone(self.session.lobby)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])

    def test_leaving_with_a_guest_half_way_in_drops_it(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.host.update(TICK_NS)
        self.host.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)

    def test_a_second_room_on_the_same_pc_says_so_and_is_not_announced(self) -> None:
        self.net.port_taken = True
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.update(TICK_NS)
        self.host.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(HOST_TITLE, ROOM_TAKEN))
        self.assertTrue(_fits(surface))
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self.sockets[0].sent, [])
        self.assertIs(self.host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_once_the_other_room_closes_this_pc_can_host_again(self) -> None:
        self.net.port_taken = True
        self.host.enter()
        self.host.exit()
        self.net.port_taken = False
        self.host.enter()
        self.assertEqual(drawn_pixels(self.host), _window_with(HOST_TITLE, (HOCKEY, WAITING, f"Este PC: {LOCAL_IP}")))

    def test_with_no_udp_port_for_the_guest_it_says_there_is_no_network(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.net.no_ports = True
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertEqual(drawn_pixels(self.host), _window_with(HOST_TITLE, NO_NETWORK))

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
        host = HostRoomScreen(_no_network, self.net.listen, self.session)
        host.enter()
        self.assertIsNone(host.network)
        self.assertEqual(self.net.listeners, [])  # nobody could find the room, so nobody is waited for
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
        self.assertEqual(colour_mask(surface, CHOSEN_COLOUR).count(), 0)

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
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = room_session(self.net)
        self.find: FindRoomScreen = FindRoomScreen(self._finder, self.session)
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

    def test_only_keys_that_do_something_sound_moving_needs_two_rooms_and_joining_one(self) -> None:
        audio = record_sounds(self)
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])  # nothing to choose nor to join: no answer to give
        self._hear("10.0.0.1")
        self.find.key_down(pygame.K_DOWN)
        self.assertEqual(audio.played, [])  # one room: the choice stays where it was
        self._hear("10.0.0.2")
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_CONFIRM])
        self.find.key_down(BACK_KEY)
        self.assertEqual(audio.played[-1], Sound.MENU_BACK)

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
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, lines, choices=MAX_ROOMS_SHOWN))

    def test_more_rooms_than_shown_still_fit_the_window(self) -> None:
        for n in range(MAX_ROOMS_SHOWN + 10):
            self._announce(f"255.255.255.{25 + n}")
        self.find.update(TICK_NS)
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertTrue(_fits(surface))

    def _hear(self, *ips: str) -> None:
        for ip in ips:
            self._announce(ip)
        self.find.update(TICK_NS)

    def _rooms(self, *last_numbers: int) -> list[str]:
        return [f"Hóquei · 10.0.0.{n}" for n in last_numbers]

    def test_with_no_room_nothing_looks_chosen_and_enter_and_the_arrows_do_nothing(self) -> None:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertEqual(colour_mask(surface, CHOSEN_COLOUR).count(), 0)
        for key in (pygame.K_RETURN, pygame.K_DOWN, pygame.K_UP):
            self.assertIsNone(self.find.key_down(key))
        self.assertEqual(self.net.dialled, [])

    def test_the_first_room_heard_is_the_chosen_one(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=0))

    def test_down_and_up_move_the_choice_and_go_round(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        for key, chosen in ((pygame.K_DOWN, 1), (pygame.K_DOWN, 0), (pygame.K_UP, 1), (pygame.K_UP, 0)):
            self.assertIsNone(self.find.key_down(key))
            self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=chosen))

    def test_enter_joins_the_chosen_room(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.find.key_down(pygame.K_DOWN)
        self.assertIs(self.find.key_down(pygame.K_RETURN), FlowEvent.JOIN)
        self.assertEqual(self.net.dialled, ["10.0.0.2"])
        self.assertIsNotNone(self.session.lobby)

    def test_only_the_rooms_shown_can_be_chosen(self) -> None:
        self._hear(*(f"10.0.0.{n}" for n in range(1, MAX_ROOMS_SHOWN + 4)))
        self.find.key_down(pygame.K_UP)  # round from the first to the last one shown
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, [f"10.0.0.{MAX_ROOMS_SHOWN}"])

    def test_the_choice_stays_on_its_room_when_an_earlier_one_leaves_the_list(self) -> None:
        self._hear("10.0.0.1")
        self._announce("10.0.0.2")
        self._announce("10.0.0.3")
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)  # the first room is about to be dropped
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_DOWN)  # the third room
        self.find.update(TICK_NS)  # the first one leaves the list
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(2, 3), choices=2, chosen=1))
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, ["10.0.0.3"])

    def test_when_the_chosen_room_leaves_the_first_one_is_chosen(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2", "10.0.0.3")
        self.find.key_down(pygame.K_DOWN)  # the second room
        self._announce("10.0.0.1")
        self._announce("10.0.0.3")  # the other two go on announcing
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)
        self.find.update(TICK_NS)  # the second room has been silent too long
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 3), choices=2, chosen=0))

    def test_a_join_with_no_udp_port_says_there_is_no_network(self) -> None:
        self._hear("10.0.0.1")
        self.net.no_ports = True
        self.assertIsNone(self.find.key_down(pygame.K_RETURN))
        self.assertIsNone(self.find.network)
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, NO_NETWORK))


class JoiningScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = room_session(self.net)
        self.joining: JoiningScreen = JoiningScreen(self.session)

    def _pick_a_room(self) -> None:
        """What the list of rooms does on Enter, just before the flow moves here."""
        self.session.join(HOST_IP)
        self.joining.enter()

    def test_it_says_it_is_connecting_and_enter_does_nothing(self) -> None:
        self._pick_a_room()
        self.assertEqual(drawn_pixels(self.joining), _window_with(JOIN_TITLE, (JOINING,)))
        self.assertIsNone(self.joining.key_down(pygame.K_RETURN))

    def test_the_hosts_welcome_opens_the_lobby(self) -> None:
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))  # connected: the Join goes out
        self.net.far_ends[0].send(Welcome(MinigameId.HOCKEY, HOST_UDP_PORT))
        self.assertIs(self.joining.update(TICK_NS), FlowEvent.JOINED)
        self.joining.exit()  # the flow moves on to the lobby
        self.assertTrue(lobby_of(self.session).joined)  # and the room goes with it
        self.assertFalse(self.net.ports[0].closed)

    def test_a_room_that_is_gone_says_so_and_esc_goes_back(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))
        surface = pygame.Surface(SIZE)
        self.joining.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(JOIN_TITLE, JOIN_FAILED))
        self.assertTrue(_fits(surface))
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_host_that_never_answers_fails_the_join(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)  # connected, and the Join goes out
        self.assertIsNone(self.joining.update(JOIN_TIMEOUT_NS))
        self.assertEqual(drawn_pixels(self.joining), _window_with(JOIN_TITLE, JOIN_FAILED))

    def test_giving_up_ends_the_connection_under_way(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)
        self.joining.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.net.links[0].closed)
        self.assertTrue(self.net.ports[0].closed)

    def test_going_back_after_a_failed_join_frees_the_port(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.joining.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.net.ports[0].closed)

    def test_a_new_try_after_a_failed_one_starts_clean(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.joining.exit()
        self.net.refused = False
        self._pick_a_room()
        self.assertEqual(drawn_pixels(self.joining), _window_with(JOIN_TITLE, (JOINING,)))


class LobbyScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        """Two PCs in the same room, each on its lobby screen: `here` is the guest's, `there` the
        host's."""
        self.here_net: FakeRoomNetwork = FakeRoomNetwork()
        self.there_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = room_session(self.here_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = room_session(self.there_net)
        self.guest.join(HOST_IP)
        self.host.host(self.here_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.here_matches: StubMatches = StubMatches()
        self.there_matches: StubMatches = StubMatches()
        self.here: LobbyScreen = LobbyScreen(self.guest, make_room_screen(self.guest, self.here_matches))
        self.there: LobbyScreen = LobbyScreen(self.host, make_room_screen(self.host, self.there_matches))
        self.here.enter()
        self.there.enter()

    def _lines(self, *lines: str) -> bytes:
        return _window_with(LOBBY_TITLE, lines, LOBBY_HINT)

    def test_it_shows_the_minigame_and_that_nobody_said_yes_yet(self) -> None:
        for screen in (self.here, self.there):
            self.assertEqual(drawn_pixels(screen), self._lines(HOCKEY, YOU_WAITING, OTHER_WAITING))

    def test_enter_is_this_players_yes_and_the_other_side_sees_it(self) -> None:
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))
        self.assertEqual(drawn_pixels(self.here), self._lines(HOCKEY, YOU_READY, OTHER_WAITING))
        self.assertIsNone(self.there.update(TICK_NS))
        self.assertEqual(drawn_pixels(self.there), self._lines(HOCKEY, YOU_WAITING, OTHER_READY))

    def test_the_yes_and_leaving_each_sound_and_a_second_yes_does_not(self) -> None:
        audio = record_sounds(self)
        self.here.key_down(pygame.K_RETURN)
        self.here.key_down(pygame.K_RETURN)  # the yes is not taken back nor said again
        self.here.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = drawn_pixels(self.here)
        self.here.update(TICK_NS)
        self.assertEqual(drawn_pixels(self.here), before)

    def test_with_both_yeses_the_host_starts_the_match_and_both_go_to_it(self) -> None:
        self.here.key_down(pygame.K_RETURN)
        self.assertIsNone(self.there.update(TICK_NS))
        self.there.key_down(pygame.K_RETURN)  # the host's yes starts the match inside the lobby's `ready`
        self.assertIs(self.there.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.here.update(TICK_NS), FlowEvent.STARTED)  # the host's start came
        self.assertEqual([(match.number, match.hosting) for match in self.there_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.here_matches.made], [(FIRST_NUMBER, False)])

    def test_after_the_start_another_enter_is_not_a_yes_to_the_rematch(self) -> None:
        """The lobby would take it for one (its contract): in the frame of the host's own yes,
        before the update moves the flow, the screen reads no more of its keys."""
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        self.there.key_down(pygame.K_RETURN)  # starts the match
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))  # a second press in the same frame
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))  # the guest's: its yes is given, so the lobby sends nothing
        self.assertFalse(lobby_of(self.host).local_ready)
        self.assertEqual(self.here_net.far_ends[0].sent.count(Ready()), 1)
        self.assertEqual(self.here_net.links[0].sent.count(Ready()), 1)

    def test_esc_leaves_the_room_and_the_other_side_is_told(self) -> None:
        self.assertIs(self.here.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)
        self.assertTrue(self.here_net.ports[0].closed)
        self.there.update(TICK_NS)
        self.assertEqual(drawn_pixels(self.there), self._lines(OTHER_LEFT))

    def test_a_connection_that_falls_is_said_and_esc_still_leaves(self) -> None:
        self.here_net.links[0].close()  # the guest's Wi-Fi fell: the stream ends with no Leave
        self.there.update(TICK_NS)
        self.assertEqual(drawn_pixels(self.there), self._lines(CONNECTION_LOST))
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))
        self.assertFalse(lobby_of(self.host).local_ready)
        self.assertIs(self.there.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.host.lobby)
        self.assertTrue(self.there_net.ports[0].closed)

    def test_a_yes_to_a_room_that_ended_says_nothing(self) -> None:
        self.here.key_down(BACK_KEY)  # the guest leaves
        self.there.update(TICK_NS)
        audio = record_sounds(self)
        self.there.key_down(pygame.K_RETURN)  # the room is over: nobody to say yes to
        self.assertEqual(audio.played, [])

    def test_every_text_of_the_lobby_fits_the_window(self) -> None:
        surface = pygame.Surface(SIZE)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        for screen in (self.here, self.there):
            screen.draw(surface)
            self.assertTrue(_fits(surface))
        self.there.key_down(pygame.K_RETURN)
        self.there.draw(surface)
        self.assertTrue(_fits(surface))
        self.there.key_down(BACK_KEY)
        self.here.update(TICK_NS)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))

    def test_with_no_room_it_says_the_connection_fell(self) -> None:
        self.guest.leave()
        self.here.enter()
        self.assertEqual(drawn_pixels(self.here), self._lines(CONNECTION_LOST))


if __name__ == "__main__":
    unittest.main()
