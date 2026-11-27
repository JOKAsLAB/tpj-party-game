import socket
import unittest

from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.state import MinigameId
from party.net.rooms import (
    ANNOUNCE_INTERVAL_NS,
    ANNOUNCEMENT,
    GROUP,
    MAGIC,
    MAX_READS_PER_FRAME,
    PORT,
    ROOM_TIMEOUT_NS,
    TTL,
    VERSION,
    Room,
    RoomAnnouncer,
    RoomFinder,
    RoomList,
    pack_announcement,
    unpack_announcement,
)
from tests.doubles import ANY_CARD, FakeSocket

WIFI: str = "192.168.1.98"
VIRTUAL: str = "172.20.0.1"  # a card of WSL or Hyper-V, where the other PC never is
HOST: tuple[str, int] = ("192.168.1.50", 61000)  # where an announcement comes from: an IP, any port
OTHER_HOST: tuple[str, int] = ("192.168.1.51", 61000)
FRAME_NS: int = 16_666_666  # one frame at 60 FPS
HOTSPOT_GAP_NS: int = 3 * NANOSECONDS_PER_SECOND  # the slowest discovery measured (ADR 0007)


class AnnouncementTest(unittest.TestCase):
    def test_an_announcement_says_which_minigame_in_six_bytes(self) -> None:
        for minigame in MinigameId:
            datagram = pack_announcement(minigame)
            self.assertEqual(len(datagram), 6)
            self.assertIs(unpack_announcement(datagram), minigame)

    def test_a_datagram_of_another_size_is_not_an_announcement(self) -> None:
        datagram = pack_announcement(MinigameId.HOCKEY)
        for wrong in (b"", datagram[:-1], datagram + b"\0"):
            with self.subTest(size=len(wrong)), self.assertRaises(ValueError):
                unpack_announcement(wrong)

    def test_another_programs_datagram_is_not_an_announcement(self) -> None:
        with self.assertRaises(ValueError):
            unpack_announcement(ANNOUNCEMENT.pack(b"ABCD", VERSION, MinigameId.HOCKEY))

    def test_an_announcement_of_another_version_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_announcement(ANNOUNCEMENT.pack(MAGIC, VERSION + 1, MinigameId.HOCKEY))

    def test_an_announcement_of_an_unknown_minigame_is_refused(self) -> None:
        unknown = max(MinigameId) + 1
        with self.assertRaises(ValueError):
            unpack_announcement(ANNOUNCEMENT.pack(MAGIC, VERSION, unknown))


class RoomListTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rooms: RoomList = RoomList()

    def _frame(self, elapsed_ns: int) -> None:
        """A frame with nothing read, as the finder runs one: the time, then the silent rooms."""
        self.rooms.advance(elapsed_ns)
        self.rooms.drop_silent()

    def test_the_clock_alone_drops_no_room(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self.rooms.advance(ROOM_TIMEOUT_NS)
        self.assertEqual(len(self.rooms.rooms), 1)
        self.rooms.drop_silent()
        self.assertEqual(self.rooms.rooms, ())

    def test_the_list_starts_empty(self) -> None:
        self.assertEqual(self.rooms.rooms, ())
        self.assertEqual(self.rooms.version, 0)

    def test_an_announcement_adds_its_room(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self.assertEqual(self.rooms.rooms, (Room(HOST[0], MinigameId.HOCKEY),))
        self.assertEqual(self.rooms.version, 1)

    def test_a_room_heard_again_is_the_same_room_and_no_change(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self._frame(ANNOUNCE_INTERVAL_NS)
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self.assertEqual(len(self.rooms.rooms), 1)
        self.assertEqual(self.rooms.version, 1)

    def test_rooms_stay_in_the_order_they_were_first_heard(self) -> None:
        self.rooms.heard(OTHER_HOST[0], MinigameId.HOCKEY)
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self.rooms.heard(OTHER_HOST[0], MinigameId.HOCKEY)
        self.assertEqual([room.ip for room in self.rooms.rooms], [OTHER_HOST[0], HOST[0]])

    def test_a_room_announced_on_time_never_leaves(self) -> None:
        for _ in range(4 * ROOM_TIMEOUT_NS // ANNOUNCE_INTERVAL_NS):
            self.rooms.heard(HOST[0], MinigameId.HOCKEY)
            self._frame(ANNOUNCE_INTERVAL_NS)
        self.assertEqual(len(self.rooms.rooms), 1)
        self.assertEqual(self.rooms.version, 1)

    def test_a_room_silent_for_the_timeout_leaves_and_not_before(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self._frame(ROOM_TIMEOUT_NS - 1)
        self.assertEqual(len(self.rooms.rooms), 1)
        self._frame(1)
        self.assertEqual(self.rooms.rooms, ())
        self.assertEqual(self.rooms.version, 2)

    def test_the_timeout_outlasts_the_longest_gap_seen_on_the_hotspot(self) -> None:
        """ADR 0007: a discovery on the phone's hotspot took 3 s; a room must not blink out."""
        self.assertGreater(ROOM_TIMEOUT_NS, HOTSPOT_GAP_NS)

    def test_only_the_silent_room_leaves(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self._frame(ROOM_TIMEOUT_NS - ANNOUNCE_INTERVAL_NS)
        self.rooms.heard(OTHER_HOST[0], MinigameId.HOCKEY)
        self._frame(ANNOUNCE_INTERVAL_NS)
        self.assertEqual(self.rooms.rooms, (Room(OTHER_HOST[0], MinigameId.HOCKEY),))

    def test_time_going_by_with_no_change_keeps_the_version(self) -> None:
        self._frame(ROOM_TIMEOUT_NS)
        self.assertEqual(self.rooms.version, 0)


class RoomAnnouncerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sock: FakeSocket = FakeSocket()

    def _announcer(self, addresses: tuple[str, ...] = (WIFI,)) -> RoomAnnouncer:
        return RoomAnnouncer(MinigameId.HOCKEY, self.sock, addresses)

    def test_the_socket_keeps_the_announcement_on_this_network_and_never_blocks(self) -> None:
        self._announcer()
        self.assertEqual(self.sock.options[(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL)], TTL)
        self.assertEqual(TTL, 1)
        self.assertFalse(self.sock.blocking)
        self.assertEqual(self.sock.sent, [])  # nothing until the first frame

    def test_the_first_frame_announces_the_room_to_the_group(self) -> None:
        self._announcer().update(FRAME_NS)
        self.assertEqual(self.sock.sent, [(WIFI, pack_announcement(MinigameId.HOCKEY), (GROUP, PORT))])

    def test_the_group_is_a_class_d_address_of_local_scope(self) -> None:
        """P8 p.4: class D starts with the bits 1110; RFC 2365: 239.255.0.0/16 is the local scope."""
        first, second = (int(part) for part in GROUP.split(".")[:2])
        self.assertEqual(first >> 4, 0b1110)
        self.assertEqual((first, second), (239, 255))

    def test_it_announces_again_after_the_interval_and_not_before(self) -> None:
        announcer = self._announcer()
        announcer.update(FRAME_NS)
        announcer.update(ANNOUNCE_INTERVAL_NS - 1)
        self.assertEqual(len(self.sock.sent), 1)
        announcer.update(1)
        self.assertEqual(len(self.sock.sent), 2)

    def test_a_long_frame_announces_once(self) -> None:
        announcer = self._announcer()
        announcer.update(FRAME_NS)
        announcer.update(10 * ANNOUNCE_INTERVAL_NS)  # the window was dragged, say
        announcer.update(FRAME_NS)
        self.assertEqual(len(self.sock.sent), 2)

    def test_every_card_gets_the_announcement(self) -> None:
        self._announcer((VIRTUAL, WIFI)).update(FRAME_NS)
        self.assertEqual([card for card, _, _ in self.sock.sent], [VIRTUAL, WIFI])

    def test_a_card_that_is_down_leaves_the_others_announcing(self) -> None:
        self.sock.down.add(VIRTUAL)
        self._announcer((VIRTUAL, WIFI)).update(FRAME_NS)
        self.assertEqual([card for card, _, _ in self.sock.sent], [WIFI])

    def test_with_every_card_down_there_is_no_network(self) -> None:
        self.sock.down.update((VIRTUAL, WIFI))
        with self.assertRaises(OSError):
            self._announcer((VIRTUAL, WIFI)).update(FRAME_NS)

    def test_with_no_card_listed_the_system_picks_one(self) -> None:
        self._announcer(()).update(FRAME_NS)
        self.assertEqual([card for card, _, _ in self.sock.sent], [ANY_CARD])

    def test_closing_closes_the_socket(self) -> None:
        self._announcer().close()
        self.assertTrue(self.sock.closed)


class RoomFinderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sock: FakeSocket = FakeSocket()

    def _finder(self, addresses: tuple[str, ...] = (WIFI,)) -> RoomFinder:
        return RoomFinder(self.sock, addresses)

    def test_a_frame_as_long_as_the_timeout_keeps_the_rooms_heard_in_it_in_their_places(self) -> None:
        """A dragged window or a breakpoint stalls the loop; what is read after it was heard now."""
        finder = self._finder()
        for host in (HOST, OTHER_HOST):
            self.sock.inbox.append((pack_announcement(MinigameId.HOCKEY), host))
        finder.update(FRAME_NS)
        for host in (OTHER_HOST, HOST):  # the stalled frame reads them the other way round
            self.sock.inbox.append((pack_announcement(MinigameId.HOCKEY), host))
        finder.update(ROOM_TIMEOUT_NS)
        self.assertEqual([room.ip for room in finder.rooms], [HOST[0], OTHER_HOST[0]])

    def _announce(self, host: tuple[str, int] = HOST) -> None:
        self.sock.inbox.append((pack_announcement(MinigameId.HOCKEY), host))

    def test_it_listens_on_the_port_with_no_address_and_never_blocks(self) -> None:
        """Binding to the group's address fails on Windows (WinError 10049)."""
        self._finder()
        self.assertEqual(self.sock.bound, ("", PORT))
        self.assertEqual(self.sock.options[(socket.SOL_SOCKET, socket.SO_REUSEADDR)], 1)
        self.assertFalse(self.sock.blocking)

    def test_it_joins_the_group_on_every_card(self) -> None:
        self._finder((VIRTUAL, WIFI))
        self.assertEqual(self.sock.joined, [VIRTUAL, WIFI])
        membership = self.sock.options[(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP)]
        self.assertEqual(membership, socket.inet_aton(GROUP) + socket.inet_aton(WIFI))

    def test_with_no_card_listed_it_joins_where_the_system_says(self) -> None:
        self._finder(())
        self.assertEqual(self.sock.joined, [ANY_CARD])

    def test_a_card_that_cannot_join_leaves_the_others_listening(self) -> None:
        self.sock.down.add(VIRTUAL)
        self._finder((VIRTUAL, WIFI))
        self.assertEqual(self.sock.joined, [WIFI])

    def test_with_no_card_joined_there_is_no_network(self) -> None:
        self.sock.down.update((VIRTUAL, WIFI))
        with self.assertRaises(OSError):
            self._finder((VIRTUAL, WIFI))

    def test_an_announcement_shows_the_room_with_the_ip_it_came_from(self) -> None:
        finder = self._finder()
        self._announce()
        finder.update(FRAME_NS)
        self.assertEqual(finder.rooms, (Room(HOST[0], MinigameId.HOCKEY),))
        self.assertEqual(finder.version, 1)

    def test_a_frame_with_nothing_to_read_changes_nothing(self) -> None:
        finder = self._finder()
        finder.update(FRAME_NS)
        self.assertEqual(finder.rooms, ())

    def test_a_foreign_datagram_is_counted_and_the_next_one_still_read(self) -> None:
        finder = self._finder()
        self.sock.inbox.append((b"hello world", OTHER_HOST))
        self._announce()
        finder.update(FRAME_NS)
        self.assertEqual(finder.ignored, 1)
        self.assertEqual(finder.rooms, (Room(HOST[0], MinigameId.HOCKEY),))

    def test_a_frame_reads_a_bounded_number_of_datagrams(self) -> None:
        finder = self._finder()
        for _ in range(MAX_READS_PER_FRAME + 1):
            self.sock.inbox.append((b"flood", OTHER_HOST))
        finder.update(FRAME_NS)
        self.assertEqual(finder.ignored, MAX_READS_PER_FRAME)
        self.assertEqual(len(self.sock.inbox), 1)  # read on the next frame

    def test_a_host_that_stops_announcing_leaves_the_list(self) -> None:
        finder = self._finder()
        self._announce()
        finder.update(FRAME_NS)
        finder.update(ROOM_TIMEOUT_NS)
        self.assertEqual(finder.rooms, ())

    def test_a_network_that_fails_while_listening_says_so(self) -> None:
        finder = self._finder()
        self.sock.error = OSError("the network is down")
        with self.assertRaises(OSError):
            finder.update(FRAME_NS)

    def test_closing_closes_the_socket(self) -> None:
        self._finder().close()
        self.assertTrue(self.sock.closed)


if __name__ == "__main__":
    unittest.main()
