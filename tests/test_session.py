import unittest

from party.core.loop import TICK_NS
from party.core.state import MinigameId
from party.net.link import ANY_ADDRESS
from party.net.lobby import GuestLobby, HostLobby, Lobby, LobbyEvent, MatchNumbers
from party.net.session import RoomSession
from tests.doubles import FakeLink, FakeRoomNetwork

HOST_IP: str = "192.168.1.50"  # where the room's host is, as the guest heard it
GUEST_IP: str = "192.168.1.98"  # the other PC, when it is the one that hosts
FIRST_NUMBER: int = 41  # the first PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the second PC's own
FRAME_NS: int = TICK_NS  # a frame as long as one tick of the game loop


def _lobby(session: RoomSession) -> Lobby:
    lobby = session.lobby
    if lobby is None:
        raise AssertionError("in no room")
    return lobby


def _refuses(ip: str) -> FakeLink:
    raise OSError("no socket to connect with")


class RoomSessionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.first_net: FakeRoomNetwork = FakeRoomNetwork()
        self.second_net: FakeRoomNetwork = FakeRoomNetwork()
        self.first: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.first_net.open_port, self.first_net.connect
        )
        self.second: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(OTHER_FIRST_NUMBER), self.second_net.open_port, self.second_net.connect
        )

    def _meet(self, host: RoomSession, guest: RoomSession, guest_net: FakeRoomNetwork) -> None:
        """The guest connects, the host accepts, and frames go by until the two know each other."""
        guest.join(HOST_IP)
        host.host(guest_net.far_ends[-1])
        guest.update(FRAME_NS)  # connected: says who it is
        host.update(FRAME_NS)  # welcomes it
        guest.update(FRAME_NS)

    def _play(self, host: RoomSession, guest: RoomSession) -> int:
        """Both say yes, and the match starts; returns its number."""
        guest.ready()
        host.update(FRAME_NS)
        host.ready()
        guest.update(FRAME_NS)
        number = _lobby(host).match_number
        if number is None:
            raise AssertionError("no match started")
        return number

    def test_in_no_room_nothing_happens_and_leaving_is_safe(self) -> None:
        self.assertIsNone(self.first.lobby)
        self.assertIsNone(self.first.ended)
        self.assertEqual(list(self.first.update(FRAME_NS)), [])
        self.assertEqual(list(self.first.ready()), [])
        self.first.leave()
        self.assertEqual(self.first_net.ports, [])

    def test_the_host_side_is_the_referee_on_a_udp_port_of_its_own(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertIsInstance(self.first.lobby, HostLobby)
        self.assertEqual(_lobby(self.first).udp_port, self.first_net.ports[0].port)

    def test_the_hosts_port_binds_to_the_ip_the_guest_dialled_and_the_guests_to_every_card(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertEqual(self.first_net.ports[0].ip, HOST_IP)  # its states leave from where the guest expects them
        self.assertEqual(self.second_net.ports[0].ip, ANY_ADDRESS)

    def test_once_the_two_know_each_other_each_port_is_aimed_at_the_other_pc(self) -> None:
        self.second_net.ip = GUEST_IP
        self._meet(self.first, self.second, self.second_net)
        host_port, guest_port = self.first_net.ports[0], self.second_net.ports[0]
        self.assertEqual(host_port.peer, (GUEST_IP, guest_port.port))
        self.assertEqual(guest_port.peer, (HOST_IP, host_port.port))
        self.assertIs(self.first.port, host_port)
        self.assertIs(self.second.port, guest_port)

    def test_before_the_two_know_each_other_the_port_is_not_aimed(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertIsNone(self.first_net.ports[0].peer)
        self.assertIsNone(self.second_net.ports[0].peer)

    def test_only_the_host_side_hosts(self) -> None:
        self.assertFalse(self.first.hosting)
        self._meet(self.first, self.second, self.second_net)
        self.assertTrue(self.first.hosting)
        self.assertFalse(self.second.hosting)
        self.first.leave()
        self.assertFalse(self.first.hosting)
        self.assertIsNone(self.first.port)

    def test_the_guest_side_dials_the_rooms_ip(self) -> None:
        self.second.join(HOST_IP)
        self.assertEqual(self.second_net.dialled, [HOST_IP])
        self.assertIsInstance(self.second.lobby, GuestLobby)
        self.assertEqual(_lobby(self.second).udp_port, self.second_net.ports[0].port)

    def test_the_two_meet_and_learn_each_others_udp_port(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertTrue(_lobby(self.first).joined)
        self.assertTrue(_lobby(self.second).joined)
        self.assertEqual(_lobby(self.first).peer_udp_port, self.second_net.ports[0].port)
        self.assertEqual(_lobby(self.second).peer_udp_port, self.first_net.ports[0].port)

    def test_a_match_starts_with_both_yeses_and_the_hosts_number(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertEqual(list(self.second.ready()), [])
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_READY])
        self.assertEqual(list(self.first.ready()), [LobbyEvent.STARTED])
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(_lobby(self.first).match_number, FIRST_NUMBER)
        self.assertEqual(_lobby(self.second).match_number, FIRST_NUMBER)

    def test_the_match_numbers_go_on_from_room_to_room_whoever_hosts(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertEqual(self._play(self.first, self.second), FIRST_NUMBER)
        self.second.leave()
        self.first.leave()
        self._meet(self.second, self.first, self.first_net)  # the roles swap
        self.assertEqual(self._play(self.second, self.first), FIRST_NUMBER + 1)

    def test_leaving_tells_the_other_side_and_closes_the_link_and_the_port(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.assertIsNone(self.second.lobby)
        self.assertTrue(self.second_net.links[0].closed)
        self.assertTrue(self.second_net.ports[0].closed)
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_LEFT])

    def test_the_reason_a_room_ended_stays_until_this_pc_leaves(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.first.update(FRAME_NS)
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)
        self.first.update(FRAME_NS)  # a later frame with nothing new
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)
        self.assertTrue(_lobby(self.first).closed)  # the lobby stays, closed, for the screen to read
        self.assertFalse(self.first_net.ports[0].closed)
        self.first.leave()
        self.assertIsNone(self.first.ended)
        self.assertIsNone(self.first.lobby)
        self.assertTrue(self.first_net.ports[0].closed)

    def test_a_connection_that_falls_is_told_apart_from_a_player_who_left(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second_net.links[0].close()  # the Wi-Fi fell: the stream ends with no Leave
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.CONNECTION_LOST])
        self.assertIs(self.first.ended, LobbyEvent.CONNECTION_LOST)

    def test_a_silent_match_ends_the_room_as_a_fall_on_both_sides(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self._play(self.first, self.second)
        self.first.lose()  # the match heard nothing from the other PC for too long
        self.assertIs(self.first.ended, LobbyEvent.CONNECTION_LOST)
        self.assertFalse(self.first.joined)
        self.assertFalse(self.first_net.ports[0].closed)  # it stays until this PC leaves, as after any ending
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.CONNECTION_LOST])  # not OTHER_LEFT

    def test_losing_keeps_the_first_reason_and_does_nothing_in_no_room(self) -> None:
        self.first.lose()
        self.assertIsNone(self.first.ended)
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.first.update(FRAME_NS)
        self.first.lose()  # the silence comes after the Leave: the player did leave
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)

    def test_a_room_that_is_gone_fails_the_join(self) -> None:
        self.second_net.refused = True
        self.second.join(HOST_IP)
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.FAILED])
        self.assertIs(self.second.ended, LobbyEvent.FAILED)

    def test_a_reason_from_the_room_before_does_not_stay_on_the_next(self) -> None:
        self.second_net.refused = True
        self.second.join(HOST_IP)
        self.second.update(FRAME_NS)
        self.second_net.refused = False
        self.second.join(HOST_IP)
        self.assertIsNone(self.second.ended)

    def test_a_new_room_leaves_the_one_before(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.join(GUEST_IP)
        self.assertTrue(self.second_net.links[0].closed)
        self.assertEqual([port.closed for port in self.second_net.ports], [True, False])
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_LEFT])

    def test_a_host_with_no_udp_port_closes_the_guests_connection(self) -> None:
        link = FakeLink()
        self.first_net.no_ports = True
        with self.assertRaises(OSError):
            self.first.host(link)
        self.assertTrue(link.closed)
        self.assertIsNone(self.first.lobby)

    def test_a_guest_with_no_udp_port_does_not_connect(self) -> None:
        self.second_net.no_ports = True
        with self.assertRaises(OSError):
            self.second.join(HOST_IP)
        self.assertEqual(self.second_net.dialled, [])
        self.assertIsNone(self.second.lobby)

    def test_a_connect_that_fails_closes_the_port_it_had_opened(self) -> None:
        guest = RoomSession(MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.second_net.open_port, _refuses)
        with self.assertRaises(OSError):
            guest.join(HOST_IP)
        self.assertTrue(self.second_net.ports[0].closed)
        self.assertIsNone(guest.lobby)


if __name__ == "__main__":
    unittest.main()
