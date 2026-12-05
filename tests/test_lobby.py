import struct
import unittest

from party.core.loop import TICK_NS
from party.core.state import MinigameId
from party.minigames.hockey.state import HockeyState
from party.minigames.paint.state import MAX_SEED, PaintState
from party.minigames.petanque.state import PetanqueState
from party.net.lobby import (
    JOIN,
    JOIN_TIMEOUT_NS,
    MAGIC,
    VERSION,
    GuestLobby,
    HostLobby,
    Join,
    Leave,
    LinkEvent,
    LobbyEvent,
    MatchNumbers,
    Message,
    MessageReader,
    MessageType,
    Ready,
    Start,
    Throw,
    ThrowInbox,
    Welcome,
    pack,
    unpack_from,
)
from tests.doubles import FakeLink

UDP_PORT: int = 50123  # any port the system could give
HOST_PORT: int = 50124  # where the host takes the guest's commands; any will do
GUEST_PORT: int = 50125  # where the guest takes the host's states; any will do
FIRST_NUMBER: int = 41  # the host's first match number; the game draws it at random
GUEST_FIRST_NUMBER: int = 200  # the guest PC's own first number, which it would give if it hosted
FRAME_NS: int = TICK_NS  # a frame as long as one tick of the game loop
LONG_SILENCE_NS: int = 10 * JOIN_TIMEOUT_NS  # a player who takes long to say yes
EVERY_MESSAGE: tuple[Message, ...] = (
    Join(UDP_PORT), Welcome(MinigameId.HOCKEY, UDP_PORT), Ready(), Start(7, 4_000_000_000), Leave(), Throw(7, -1.5, 0.5),
)
EXPECTED_SIZES: dict[type, int] = {Join: 8, Welcome: 4, Ready: 1, Start: 6, Leave: 1, Throw: 10}
AIM, CHARGE = -1.25, 0.5  # a throw's values that float32 keeps exact, so they come back equal
UNKNOWN_TYPE: int = 0  # no message starts with it
# The hockey's, the Pinta's and the petanque's states, and the version: a new format of a state or
# of a message raises VERSION, so change them here together (4: the petanque's Throw; 5: its hit
# bits, the same bytes with new values in them; 6: the Pinta's and the petanque's event bits cut,
# the same bytes again).
STATE_BYTES_AND_VERSION: tuple[int, int, int, int] = (51, 1467, 110, 6)


class MessageTest(unittest.TestCase):
    def test_every_message_comes_back_the_same(self) -> None:
        for message in EVERY_MESSAGE:
            with self.subTest(message=message):
                self.assertEqual(unpack_from(pack(message), 0), message)

    def test_sizes(self) -> None:
        for message in EVERY_MESSAGE:
            with self.subTest(message=message):
                self.assertEqual(len(pack(message)), EXPECTED_SIZES[type(message)])

    def test_a_message_is_read_at_its_offset(self) -> None:
        data = pack(Ready()) + pack(Start(200))
        self.assertEqual(unpack_from(data, 1), Start(200))

    def test_join_of_another_program_or_version_is_refused(self) -> None:
        for magic, version in ((b"HTTP", VERSION), (MAGIC, VERSION + 1)):
            with self.subTest(magic=magic, version=version), self.assertRaises(ValueError):
                unpack_from(JOIN.pack(MessageType.JOIN, magic, version, UDP_PORT), 0)

    def test_a_new_state_format_comes_with_a_new_version(self) -> None:
        """With the same version, an old game would join and drop every state of the new size."""
        sizes = (HockeyState.packed_size(), PaintState.packed_size(), PetanqueState.packed_size())
        self.assertEqual((*sizes, VERSION), STATE_BYTES_AND_VERSION)

    def test_unknown_type_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(bytes([UNKNOWN_TYPE]), 0)

    def test_unknown_minigame_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(struct.pack("!BBH", MessageType.WELCOME, 0, UDP_PORT), 0)

    def test_ports_out_of_range_are_refused(self) -> None:
        for port in (0, 65536):
            with self.subTest(port=port), self.assertRaises(ValueError):
                Join(port)
            with self.subTest(port=port), self.assertRaises(ValueError):
                Welcome(MinigameId.HOCKEY, port)

    def test_port_zero_on_the_wire_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(JOIN.pack(MessageType.JOIN, MAGIC, VERSION, 0), 0)

    def test_a_start_carries_the_seed_of_the_matchs_arena(self) -> None:
        self.assertEqual(unpack_from(pack(Start(3, MAX_SEED)), 0), Start(3, MAX_SEED))
        self.assertEqual(Start(3).seed, 0)  # a match that draws nothing from a seed
        for seed in (-1, MAX_SEED + 1):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                Start(3, seed)

    def test_match_numbers_out_of_one_byte_are_refused(self) -> None:
        self.assertEqual(Start(255).match_number, 255)
        for number in (-1, 256):
            with self.subTest(number=number), self.assertRaises(ValueError):
                Start(number)


    def test_a_throw_with_an_aim_or_charge_that_is_not_one_is_refused(self) -> None:
        for aim, charge in ((float("nan"), 0.5), (float("inf"), 0.5), (AIM, -0.1), (AIM, 1.1), (AIM, float("nan"))):
            with self.subTest(aim=aim, charge=charge), self.assertRaises(ValueError):
                Throw(7, aim, charge)


class ThrowInboxTest(unittest.TestCase):
    def test_throws_come_out_oldest_first_once(self) -> None:
        inbox = ThrowInbox()
        self.assertIsNone(inbox.take())
        inbox.put(AIM, CHARGE)
        inbox.put(0.0, 1.0)
        self.assertEqual((inbox.take(), inbox.take(), inbox.take()), ((AIM, CHARGE), (0.0, 1.0), None))

    def test_clearing_drops_what_was_not_taken(self) -> None:
        inbox = ThrowInbox()
        inbox.put(AIM, CHARGE)
        inbox.clear()
        self.assertIsNone(inbox.take())


class MessageReaderTest(unittest.TestCase):
    def test_a_message_split_byte_by_byte_comes_out_once_whole(self) -> None:
        reader = MessageReader()
        data = pack(Join(UDP_PORT))
        for byte in data[:-1]:
            self.assertEqual(reader.feed(bytes([byte])), [])
        self.assertEqual(reader.feed(data[-1:]), [Join(UDP_PORT)])

    def test_several_messages_in_one_recv_come_out_in_order(self) -> None:
        reader = MessageReader()
        stream = b"".join(pack(message) for message in EVERY_MESSAGE)
        self.assertEqual(reader.feed(stream), list(EVERY_MESSAGE))

    def test_two_messages_and_a_half_then_the_rest(self) -> None:
        reader = MessageReader()
        welcome = pack(Welcome(MinigameId.HOCKEY, UDP_PORT))
        first = pack(Ready()) + pack(Start(3)) + welcome[:2]
        self.assertEqual(reader.feed(first), [Ready(), Start(3)])
        self.assertEqual(reader.feed(welcome[2:]), [Welcome(MinigameId.HOCKEY, UDP_PORT)])

    def test_nothing_in_nothing_out(self) -> None:
        self.assertEqual(MessageReader().feed(b""), [])

    def test_an_invalid_byte_between_messages_stops_the_stream(self) -> None:
        reader = MessageReader()
        with self.assertRaises(ValueError):
            reader.feed(pack(Ready()) + bytes([UNKNOWN_TYPE]))

    def test_after_whole_messages_only_the_unfinished_one_waits(self) -> None:
        reader = MessageReader()
        join = pack(Join(UDP_PORT))
        self.assertEqual(reader.feed(join * 3 + join[:5]), [Join(UDP_PORT)] * 3)
        self.assertEqual(reader.feed(join[5:]), [Join(UDP_PORT)])
        self.assertEqual(reader.feed(b""), [])


class LobbyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._new_room(MatchNumbers(FIRST_NUMBER), MatchNumbers(GUEST_FIRST_NUMBER))

    def _new_room(self, host_numbers: MatchNumbers, guest_numbers: MatchNumbers) -> None:
        """Two lobbies over a new connection, each PC with its game's counter."""
        self.host_link: FakeLink = FakeLink()
        self.guest_link: FakeLink = FakeLink()
        self.host_link.peer, self.guest_link.peer = self.guest_link, self.host_link
        self.host: HostLobby = HostLobby(self.host_link, HOST_PORT, MinigameId.HOCKEY, host_numbers)
        self.guest: GuestLobby = GuestLobby(self.guest_link, GUEST_PORT, guest_numbers)

    def _play_a_room(self, host_numbers: MatchNumbers, guest_numbers: MatchNumbers) -> tuple[int | None, int | None]:
        """A new room plays its first match; the number each side started."""
        self._new_room(host_numbers, guest_numbers)
        self._join()
        self._start()
        return self.host.match_number, self.guest.match_number

    def _connect(self) -> None:
        """The guest's link thread connected, as it reports to the loop."""
        self.guest_link.inbox.append(LinkEvent.CONNECTED)

    def _join(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)  # sends the Join
        self.host.update(FRAME_NS)  # answers with the Welcome
        self.guest.update(FRAME_NS)

    def _start(self) -> None:
        """Both say yes, the host first, and the match starts on both sides."""
        self.host.ready()
        self.guest.update(FRAME_NS)
        self.guest.ready()
        self.host.update(FRAME_NS)
        self.guest.update(FRAME_NS)

    def test_the_guest_says_who_it_is_once_connected(self) -> None:
        self.assertEqual(self.guest.update(FRAME_NS), [])
        self._connect()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.guest_link.sent, [Join(GUEST_PORT)])

    def test_both_sides_join_and_learn_where_to_send(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.JOINED])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.JOINED])
        self.assertEqual(self.host.peer_udp_port, GUEST_PORT)
        self.assertEqual(self.guest.peer_udp_port, HOST_PORT)
        self.assertIs(self.guest.minigame, MinigameId.HOCKEY)

    def test_one_yes_starts_nothing_and_the_other_side_sees_it(self) -> None:
        self._join()
        self.assertEqual(self.host.ready(), [])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.OTHER_READY])
        self.assertTrue(self.guest.remote_ready)
        self.assertEqual(self.host.update(FRAME_NS), [])
        self.assertIsNone(self.host.match_number)

    def test_both_yeses_start_the_same_match_host_first(self) -> None:
        self._join()
        self.host.ready()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.guest.ready(), [])  # the guest waits for the host's word
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.STARTED])
        self.assertEqual((self.host.match_number, self.guest.match_number), (FIRST_NUMBER, FIRST_NUMBER))
        self.assertIsNotNone(self.host.match_seed)
        self.assertEqual(self.guest.match_seed, self.host.match_seed)  # the same arena on both PCs
        self.assertNotEqual(self.host.match_seed, 0)  # never the open arena

    def test_both_yeses_start_the_same_match_guest_first(self) -> None:
        self._join()
        self.guest.ready()
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_READY])
        self.assertEqual(self.host.ready(), [LobbyEvent.STARTED])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(self.guest.match_number, FIRST_NUMBER)

    def test_a_rematch_needs_two_new_yeses_and_gets_a_new_number(self) -> None:
        self._join()
        self._start()
        self.assertFalse(self.host.local_ready or self.host.remote_ready)
        self.assertFalse(self.guest.local_ready or self.guest.remote_ready)
        self.host.ready()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.host.match_number, FIRST_NUMBER)
        self.guest.ready()
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.STARTED])
        self.assertEqual((self.host.match_number, self.guest.match_number), (FIRST_NUMBER + 1, FIRST_NUMBER + 1))

    def test_saying_yes_twice_is_once(self) -> None:
        self._join()
        self.host.ready()
        self.host.ready()
        self.assertEqual(self.host_link.sent.count(Ready()), 1)

    def test_a_yes_before_joining_changes_nothing(self) -> None:
        self.assertEqual(self.guest.ready(), [])
        self.assertFalse(self.guest.local_ready)
        self.assertEqual(self.guest_link.sent, [])

    def test_leaving_tells_the_other_side_and_closes_both(self) -> None:
        self._join()
        self.guest.leave()
        self.assertTrue(self.guest.closed and self.guest_link.closed)
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_LEFT])
        self.assertTrue(self.host.closed and self.host_link.closed)

    def test_leaving_before_the_join_only_closes(self) -> None:
        self.guest.leave()  # its connect may still be under way, and a send would wait for it
        self.assertEqual(self.guest_link.sent, [])
        self.assertTrue(self.guest.closed and self.guest_link.closed)

    def test_a_yes_keeps_the_events_of_the_frames_update(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)
        events = self.host.update(FRAME_NS)
        self.host.ready()  # a screen may answer the update and the key in the same frame
        self.assertEqual(events, [LobbyEvent.JOINED])

    def test_a_second_yes_keeps_the_events_of_the_first(self) -> None:
        self._join()
        self.guest.ready()
        self.host.update(FRAME_NS)
        events = self.host.ready()  # both said yes: the match starts
        self.host.ready()  # a second key press in the same frame: a yes to the rematch
        self.assertEqual(events, [LobbyEvent.STARTED])

    def test_dropping_closes_without_a_word_and_the_other_side_sees_a_fall(self) -> None:
        self._join()
        self._start()
        sent = len(self.host_link.sent)
        self.host.drop()  # the match heard nothing from the guest for too long
        self.assertTrue(self.host.closed and self.host_link.closed)
        self.assertEqual(len(self.host_link.sent), sent)  # no Leave: the guest did not choose to go
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])
        self.host.drop()  # once closed, nothing more happens
        self.assertEqual(len(self.host_link.sent), sent)

    def test_leaving_after_the_connection_fell_still_closes(self) -> None:
        self._join()
        self.guest_link.broken = True
        self.guest.leave()
        self.assertTrue(self.guest.closed and self.guest_link.closed)

    def test_no_room_there_is_a_failure(self) -> None:
        self.guest_link.inbox.append(LinkEvent.REFUSED)
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.FAILED])
        self.assertTrue(self.guest_link.closed)

    def test_a_connection_that_ends_before_the_join_is_a_failure(self) -> None:
        self.host_link.inbox.append(LinkEvent.CLOSED)
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.FAILED])

    def test_a_connection_that_ends_after_the_join_is_lost(self) -> None:
        self._join()
        self.host_link.inbox.append(LinkEvent.CLOSED)
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])

    def test_a_send_that_fails_ends_the_lobby(self) -> None:
        self._join()
        self.host_link.broken = True
        self.assertEqual(self.host.ready(), [LobbyEvent.CONNECTION_LOST])
        self.assertTrue(self.host.closed and self.host_link.closed)

    def test_a_silent_guest_fails_the_room_in_time(self) -> None:
        self.assertEqual(self.host.update(JOIN_TIMEOUT_NS - 1), [])
        self.assertEqual(self.host.update(1), [LobbyEvent.FAILED])
        self.assertTrue(self.host.closed and self.host_link.closed)

    def test_a_silent_host_fails_the_guest_in_time(self) -> None:
        self.assertEqual(self.guest.update(LONG_SILENCE_NS), [])  # connecting: the link has its own deadline
        self._connect()
        self.guest.update(FRAME_NS)  # the frame of the connection, which does not count
        self.assertEqual(self.guest.update(JOIN_TIMEOUT_NS - 1), [])
        self.assertEqual(self.guest.update(1), [LobbyEvent.FAILED])

    def test_the_frame_of_the_connection_does_not_count(self) -> None:
        self._connect()  # it went through during a long frame
        self.assertEqual(self.guest.update(JOIN_TIMEOUT_NS), [])
        self.assertEqual(self.guest_link.sent, [Join(GUEST_PORT)])

    def test_a_join_that_came_in_time_counts_after_a_long_frame(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.host.update(JOIN_TIMEOUT_NS), [LobbyEvent.JOINED])

    def test_after_joining_silence_is_normal(self) -> None:
        self._join()
        self.assertEqual(self.host.update(LONG_SILENCE_NS), [])
        self.assertEqual(self.guest.update(LONG_SILENCE_NS), [])
        self.assertFalse(self.host.closed or self.guest.closed)

    def test_a_start_after_only_the_guests_yes_ends_the_lobby(self) -> None:
        self._join()
        self.guest.ready()
        self.guest_link.inbox.append(Start(FIRST_NUMBER))
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])

    def test_a_new_room_never_repeats_the_last_match_whoever_hosts(self) -> None:
        for name, swapped in (("the same host", False), ("the roles swapped", True)):
            with self.subTest(name):
                first, second = MatchNumbers(FIRST_NUMBER), MatchNumbers(GUEST_FIRST_NUMBER)
                self.assertEqual(self._play_a_room(first, second), (FIRST_NUMBER, FIRST_NUMBER))
                next_room = (second, first) if swapped else (first, second)
                self.assertEqual(self._play_a_room(*next_room), (FIRST_NUMBER + 1, FIRST_NUMBER + 1))

    def test_messages_out_of_place_end_the_lobby(self) -> None:
        cases: list[tuple[str, bool, Message]] = [  # name, to the host, message
            ("host gets a yes before the join", True, Ready()),
            ("host gets a welcome", True, Welcome(MinigameId.HOCKEY, GUEST_PORT)),
            ("host gets a start", True, Start(1)),
            ("host gets a leave before the join", True, Leave()),
            ("guest gets a join", False, Join(HOST_PORT)),
            ("guest gets a yes before the welcome", False, Ready()),
            ("guest gets a start before the welcome", False, Start(1)),
        ]
        for name, to_host, message in cases:
            with self.subTest(name):
                self.setUp()
                lobby, link = (self.host, self.host_link) if to_host else (self.guest, self.guest_link)
                link.inbox.append(message)
                self.assertEqual(lobby.update(FRAME_NS), [LobbyEvent.FAILED])
                self.assertTrue(lobby.closed and link.closed)

    def test_messages_out_of_place_after_the_join_lose_the_connection(self) -> None:
        cases: list[tuple[str, bool, list[Message]]] = [  # name, to the host, messages
            ("host gets a second join", True, [Join(GUEST_PORT)]),
            ("host gets two yeses", True, [Ready(), Ready()]),
            ("guest gets a second welcome", False, [Welcome(MinigameId.HOCKEY, HOST_PORT)]),
            ("guest gets a start with no yes", False, [Start(1)]),
            ("guest gets a start with only the host's yes", False, [Ready(), Start(1)]),
        ]
        for name, to_host, messages in cases:
            with self.subTest(name):
                self.setUp()
                self._join()
                lobby, link = (self.host, self.host_link) if to_host else (self.guest, self.guest_link)
                link.inbox.extend(messages)
                self.assertEqual(lobby.update(FRAME_NS)[-1], LobbyEvent.CONNECTION_LOST)
                self.assertTrue(lobby.closed)

    def test_a_start_with_the_last_match_number_ends_the_lobby(self) -> None:
        self._join()
        self._start()
        self.guest.ready()
        self.guest_link.inbox.extend([Ready(), Start(FIRST_NUMBER)])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.OTHER_READY, LobbyEvent.CONNECTION_LOST])

    def test_nothing_is_read_after_the_end(self) -> None:
        self._join()
        self.host_link.inbox.extend([Leave(), Ready()])
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_LEFT])
        self.assertFalse(self.host.remote_ready)

    def test_after_the_end_nothing_changes(self) -> None:
        self._join()
        self.guest.leave()
        self.host.update(FRAME_NS)
        self.host_link.inbox.append(Ready())
        self.assertEqual(self.host.update(FRAME_NS), [])
        self.assertEqual(self.host.ready(), [])
        self.host.leave()  # a second end does nothing either

    def test_invalid_udp_port_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            GuestLobby(FakeLink(), 0, MatchNumbers(FIRST_NUMBER))

    def test_a_throw_of_the_match_reaches_the_hosts_inbox_as_the_guest_sent_it(self) -> None:
        self._join()
        self._start()
        self.guest.throw(AIM, CHARGE)
        self.assertEqual(self.guest_link.sent[-1], Throw(FIRST_NUMBER, AIM, CHARGE))
        self.assertEqual(self.host.update(FRAME_NS), [])
        self.assertEqual(self.host.throws.take(), (AIM, CHARGE))
        self.assertFalse(self.host.closed)

    def test_a_throw_of_a_match_before_is_dropped_and_the_room_stays(self) -> None:
        self._join()
        self._start()
        self.guest_link.peer.inbox.append(Throw(FIRST_NUMBER - 1, AIM, CHARGE))
        self.host.update(FRAME_NS)
        self.assertIsNone(self.host.throws.take())
        self.assertFalse(self.host.closed)

    def test_a_throw_before_any_match_ends_the_lobby(self) -> None:
        self._join()
        self.host_link.inbox.append(Throw(FIRST_NUMBER, AIM, CHARGE))
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])

    def test_a_throw_to_the_guest_ends_the_lobby(self) -> None:
        """Only the guest throws by TCP: the host's throws are its own simulation's."""
        self._join()
        self._start()
        self.guest_link.inbox.append(Throw(FIRST_NUMBER, AIM, CHARGE))
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])

    def test_outside_a_match_the_guest_sends_no_throw(self) -> None:
        self._join()
        sent = len(self.guest_link.sent)
        self.guest.throw(AIM, CHARGE)
        self.assertEqual(len(self.guest_link.sent), sent)

    def test_a_new_match_starts_with_an_empty_inbox(self) -> None:
        self._join()
        self._start()
        self.host.throws.put(AIM, CHARGE)  # taken by nobody: the match ended first
        self._start()
        self.assertIsNone(self.host.throws.take())


class MatchNumbersTest(unittest.TestCase):
    def test_each_match_gets_the_next_number(self) -> None:
        numbers = MatchNumbers(FIRST_NUMBER)
        self.assertEqual([numbers.next() for _ in range(3)], [FIRST_NUMBER, FIRST_NUMBER + 1, FIRST_NUMBER + 2])

    def test_numbers_wrap_inside_one_byte(self) -> None:
        numbers = MatchNumbers(255)
        self.assertEqual([numbers.next(), numbers.next()], [255, 0])

    def test_a_match_this_pc_joined_moves_the_next_number_past_it(self) -> None:
        numbers = MatchNumbers(FIRST_NUMBER)
        numbers.follow(GUEST_FIRST_NUMBER)
        self.assertEqual(numbers.next(), GUEST_FIRST_NUMBER + 1)
        numbers.follow(255)
        self.assertEqual(numbers.next(), 0)

    def test_a_first_number_out_of_one_byte_is_refused(self) -> None:
        for first in (-1, 256):
            with self.subTest(first=first), self.assertRaises(ValueError):
                MatchNumbers(first)


if __name__ == "__main__":
    unittest.main()
