import socket
import sys
import threading
import time
import unittest
from collections.abc import Callable
from unittest import mock

from party.core.state import MinigameId
from party.net.link import (
    ANY_ADDRESS,
    CLOSE_WAIT_S,
    CONNECT_TIMEOUT_S,
    LOBBY_PORT,
    MAX_QUEUED,
    REUSE_ADDRESS,
    LobbyListener,
    TcpLink,
    connect,
    open_listener,
)
from party.net.lobby import (
    GuestLobby,
    HostLobby,
    Join,
    LinkEvent,
    LobbyEvent,
    MatchNumbers,
    Message,
    Ready,
    Welcome,
    pack,
)

LOOPBACK: str = "127.0.0.1"  # both ends on this PC: real sockets, no network needed
OTHER_LOOPBACK: str = "127.0.0.2"  # another of this PC's IPs, as a second network card is
ANY_FREE_PORT: int = 0  # the system picks one
UDP_PORT: int = 50123  # carried in the messages only; nothing listens on it
GUEST_UDP_PORT: int = 50124  # the same, for the guest
HOST_FIRST: int = 41  # the host's first match number; the game draws it at random
GUEST_FIRST: int = 200  # the guest PC's own first number
LEAVE_LIMIT_S: float = 10 * CLOSE_WAIT_S  # far above the close's wait, far below the connect's 5 s
WAIT_S: float = 2.0  # the longest a test waits for the other thread; on loopback it takes milliseconds
POLL_S: float = 0.001  # pause between two looks at the queue
QUIET_S: float = 0.2  # how long nothing must happen
SHORT_CONNECT_S: float = 0.05  # a connect's deadline that QUIET_S outlasts four times
SPLIT_AT: int = 3  # where a message is cut in two sends
GAP_S: float = 0.05  # between the two halves: long enough for them to come in two recvs
UNROUTABLE: str = "10.255.255.1"  # private, and no PC answers there: a connect that waits
INVALID_BYTE: bytes = b"\x00"  # no message starts with it


def _wait_until(condition: Callable[[], bool]) -> bool:
    deadline = time.perf_counter() + WAIT_S
    while not condition():
        if time.perf_counter() > deadline:
            return False
        time.sleep(POLL_S)
    return True


class _ResetBeforeAccept(socket.socket):
    """A listening socket whose first accept finds the caller already gone: Winsock reports it as
    WSAECONNRESET, Linux as ECONNABORTED. The next accepts are the real ones."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_STREAM)
        self.resets: int = 1

    def accept(self) -> tuple[socket.socket, tuple[str, int]]:
        if self.resets > 0:
            self.resets -= 1
            raise ConnectionResetError("the caller reset the connection before the accept")
        return super().accept()


def _accepted(listener: LobbyListener, accepted: list[TcpLink]) -> bool:
    """One look at the listener, as a frame of the room's screen; what arrives goes in `accepted`."""
    link = listener.accept()
    if link is not None:
        accepted.append(link)
    return bool(accepted)


class LinkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.listener: LobbyListener = open_listener(ANY_FREE_PORT)
        self.addCleanup(self.listener.close)

    def _link(self, link: TcpLink) -> TcpLink:
        self.addCleanup(link.close)
        return link

    def _accept(self) -> TcpLink:
        """The host's side of a connection a guest has made."""
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(self.listener, accepted)), "the guest's connection never arrived")
        return self._link(accepted[0])

    def _receive(self, link: TcpLink, count: int) -> list[Message | LinkEvent]:
        """The next `count` items of the link's queue, waiting for them."""
        items: list[Message | LinkEvent] = []

        def enough() -> bool:
            items.extend(link.poll())
            return len(items) >= count

        self.assertTrue(_wait_until(enough), f"only {items} arrived")
        return items

    def _raw_guest(self) -> socket.socket:
        """A guest that writes bytes by hand, to cut and to break messages."""
        sock = socket.create_connection((LOOPBACK, self.listener.port), timeout=WAIT_S)
        self.addCleanup(sock.close)
        return sock

    def test_nobody_has_connected_yet(self) -> None:
        self.assertIsNone(self.listener.accept())

    def test_the_guest_connects_and_the_two_talk_both_ways(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(self._receive(guest, 1), [LinkEvent.CONNECTED])
        guest.send(Join(UDP_PORT))
        self.assertEqual(self._receive(host, 1), [Join(UDP_PORT)])
        host.send(Welcome(MinigameId.HOCKEY, UDP_PORT))
        self.assertEqual(self._receive(guest, 1), [Welcome(MinigameId.HOCKEY, UDP_PORT)])

    def test_each_side_knows_the_other_pcs_ip(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(guest.peer_ip, LOOPBACK)  # the one it dialled
        self.assertEqual(host.peer_ip, LOOPBACK)  # the one the accept saw

    @unittest.skipIf(sys.platform == "darwin", "macOS answers only on 127.0.0.1 unless told otherwise")
    def test_the_host_knows_which_of_its_ips_the_guest_dialled(self) -> None:
        guest = self._link(connect(OTHER_LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(host.local_ip, OTHER_LOOPBACK)  # its UDP port binds there
        self.assertEqual(guest.local_ip, ANY_ADDRESS)  # the guest needs none

    def test_a_message_cut_in_two_sends_arrives_once_whole(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        data = pack(Join(UDP_PORT))
        guest.sendall(data[:SPLIT_AT])
        time.sleep(GAP_S)
        self.assertEqual(host.poll(), [])
        guest.sendall(data[SPLIT_AT:])
        self.assertEqual(self._receive(host, 1), [Join(UDP_PORT)])

    def test_closing_one_side_stops_its_thread_and_ends_the_other(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self._receive(guest, 1)  # connected
        time.sleep(QUIET_S)  # by now the thread waits in its recv
        self.assertTrue(guest.running)
        guest.close()
        self.assertTrue(_wait_until(lambda: not guest.running))  # the close set its recv free
        self.assertEqual(self._receive(host, 1), [LinkEvent.CLOSED])
        self.assertTrue(_wait_until(lambda: not host.running))

    def test_the_accepted_socket_waits_for_the_guest(self) -> None:
        self._raw_guest()
        host = self._accept()
        time.sleep(QUIET_S)
        self.assertTrue(host.running)  # it would end at once if the socket did not block
        self.assertEqual(host.poll(), [])

    def test_once_connected_the_guest_waits_past_the_connects_deadline(self) -> None:
        self.enterContext(mock.patch("party.net.link.CONNECT_TIMEOUT_S", SHORT_CONNECT_S))
        guest = self._link(connect(LOOPBACK, self.listener.port))
        self._accept()
        self.assertEqual(self._receive(guest, 1), [LinkEvent.CONNECTED])
        time.sleep(QUIET_S)  # nobody says anything
        self.assertTrue(guest.running)  # with the deadline left on, its recv would have ended
        self.assertEqual(guest.poll(), [])

    def test_an_invalid_byte_ends_the_link(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        guest.sendall(INVALID_BYTE)
        self.assertEqual(self._receive(host, 1), [LinkEvent.CLOSED])

    def test_after_the_first_guest_the_room_stops_listening(self) -> None:
        self._raw_guest()
        self._accept()
        self.assertTrue(self.listener.closed)
        self.assertIsNone(self.listener.accept())
        again = open_listener(self.listener.port)  # the port is free again
        again.close()

    def test_a_second_host_on_the_same_port_fails(self) -> None:
        with self.assertRaises(OSError):
            open_listener(self.listener.port)

    def test_the_port_comes_back_after_a_whole_room(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self._receive(guest, 1)
        host.close()
        guest.close()
        again = open_listener(self.listener.port)
        again.close()

    def test_no_room_there_is_refused(self) -> None:
        free = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        free.bind((LOOPBACK, ANY_FREE_PORT))
        port = free.getsockname()[1]
        free.close()  # nobody listens on it now
        guest = self._link(connect(LOOPBACK, port))
        items: list[Message | LinkEvent] = []
        deadline = time.perf_counter() + CONNECT_TIMEOUT_S + WAIT_S
        while not items and time.perf_counter() < deadline:
            items.extend(guest.poll())
            time.sleep(POLL_S)
        self.assertEqual(items, [LinkEvent.REFUSED])

    def test_a_link_closed_before_its_thread_runs_is_refused(self) -> None:
        errors: list[threading.ExceptHookArgs] = []
        self.addCleanup(setattr, threading, "excepthook", threading.excepthook)
        threading.excepthook = errors.append  # an exception the thread does not handle lands here
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.close()  # as if `close` came before the thread's first line
        link = self._link(TcpLink(sock, (LOOPBACK, self.listener.port)))
        self.assertEqual(self._receive(link, 1), [LinkEvent.REFUSED])
        self.assertEqual(errors, [])

    def test_closing_while_connecting_stops_the_thread(self) -> None:
        guest = self._link(connect(UNROUTABLE, self.listener.port))
        time.sleep(QUIET_S)  # by now the thread waits in its connect
        self.assertTrue(guest.running, "the connect ended by itself: nothing waited there")
        guest.close()
        self.assertTrue(_wait_until(lambda: not guest.running))
        self.assertEqual(guest.poll(), [LinkEvent.REFUSED])  # it ended through the connect, not a crash

    def test_a_flood_ends_the_link(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        guest.sendall(pack(Ready()) * (MAX_QUEUED + 1))  # the loop takes nothing meanwhile
        self.assertTrue(_wait_until(lambda: not host.running))
        items = host.poll()
        self.assertEqual(items[-1], LinkEvent.CLOSED)
        self.assertLessEqual(len(items), MAX_QUEUED + 1)  # the end comes on top of what fit

    def test_as_many_as_fit_wait_for_the_loop(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        guest.sendall(pack(Ready()) * MAX_QUEUED)
        time.sleep(QUIET_S)  # the thread has read them all by now
        self.assertTrue(host.running)
        self.assertEqual(host.poll(), [Ready()] * MAX_QUEUED)

    def test_the_address_is_reused_only_off_windows(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener = LobbyListener(sock, ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.assertEqual(bool(sock.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR)), REUSE_ADDRESS)
        self.assertEqual(REUSE_ADDRESS, sys.platform != "win32")

    def test_a_caller_gone_before_the_accept_leaves_the_room_listening(self) -> None:
        listener = LobbyListener(_ResetBeforeAccept(), ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.assertIsNone(listener.accept())
        self.assertFalse(listener.closed)
        guest = connect(LOOPBACK, listener.port)
        self.addCleanup(guest.close)
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(listener, accepted)))
        self.addCleanup(accepted[0].close)


class LobbiesOverTcpTest(unittest.TestCase):
    """The two lobbies over real sockets on this PC, as the screens will drive them: each frame,
    one update on each side, with the time that really went by."""

    def setUp(self) -> None:
        listener = open_listener(ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.guest: GuestLobby = GuestLobby(connect(LOOPBACK, listener.port), GUEST_UDP_PORT, MatchNumbers(GUEST_FIRST))
        self.addCleanup(self.guest.leave)
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(listener, accepted)), "the guest's connection never arrived")
        self.host: HostLobby = HostLobby(accepted[0], UDP_PORT, MinigameId.HOCKEY, MatchNumbers(HOST_FIRST))
        self.addCleanup(self.host.leave)
        self.host_events: list[LobbyEvent] = []
        self.guest_events: list[LobbyEvent] = []
        self.last_ns: int = time.perf_counter_ns()

    def _frames_until(self, condition: Callable[[], bool]) -> None:
        def framed() -> bool:
            now = time.perf_counter_ns()
            frame_ns, self.last_ns = now - self.last_ns, now
            self.host_events.extend(self.host.update(frame_ns))
            self.guest_events.extend(self.guest.update(frame_ns))
            return condition()

        self.assertTrue(_wait_until(framed), f"host saw {self.host_events}, guest saw {self.guest_events}")

    def _both_saw(self, event: LobbyEvent) -> bool:
        return event in self.host_events and event in self.guest_events

    def test_join_both_yeses_start_and_leave(self) -> None:
        self._frames_until(lambda: self._both_saw(LobbyEvent.JOINED))
        self.assertEqual((self.host.peer_udp_port, self.guest.peer_udp_port), (GUEST_UDP_PORT, UDP_PORT))
        self.host.ready()
        self.guest.ready()
        self._frames_until(lambda: self._both_saw(LobbyEvent.STARTED))
        self.assertEqual((self.host.match_number, self.guest.match_number), (HOST_FIRST, HOST_FIRST))
        self.guest.leave()
        self._frames_until(lambda: self.host.closed)
        self.assertEqual(self.host_events[-1], LobbyEvent.OTHER_LEFT)

    def test_leaving_while_connecting_returns_at_once(self) -> None:
        guest = GuestLobby(connect(UNROUTABLE, LOBBY_PORT), GUEST_UDP_PORT, MatchNumbers(GUEST_FIRST))
        time.sleep(QUIET_S)  # by now its thread waits in the connect
        started = time.perf_counter()
        guest.leave()
        self.assertLess(time.perf_counter() - started, LEAVE_LIMIT_S)


if __name__ == "__main__":
    unittest.main()
