import errno
import socket
import sys
import time
import unittest

from party.net.datagrams import ANY_PORT, MAX_DATAGRAM, MAX_READ_PER_FRAME, UdpPort, open_port
from party.net.link import ANY_ADDRESS
from party.net.lobby import MAX_PORT, MIN_PORT

LOOPBACK: str = "127.0.0.1"  # both ends on this PC: real sockets, no network needed
OTHER_LOOPBACK: str = "127.0.0.2"  # another of this PC's IPs, as a second network card is
WAIT_S: float = 2.0  # the longest a test waits for a datagram; on loopback it takes microseconds
POLL_S: float = 0.001  # pause between two reads
SETTLE_S: float = 0.05  # time for every datagram sent on loopback to reach the other socket
EXTRA: int = 5  # datagrams past the cap of one read


class _RefusesSends(socket.socket):
    """A UDP socket whose system refuses every send, as with its buffer full."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_DGRAM)

    def sendto(self, *_: object) -> int:
        raise OSError("no buffer space")


class _FailsReads(socket.socket):
    """A UDP socket whose every read fails for a reason other than size, as one the system broke."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_DGRAM)
        self.reads: int = 0

    def recvfrom(self, *_: object) -> tuple[bytes, tuple[str, int]]:
        self.reads += 1
        raise OSError(errno.ENETDOWN, "the network is down")


class UdpPortTest(unittest.TestCase):
    """With real sockets: what the system does with a port is what this file is about."""

    def _open(self) -> UdpPort:
        port = open_port()
        self.addCleanup(port.close)
        return port

    def _pair(self) -> tuple[UdpPort, UdpPort]:
        """Two ports aimed at each other, as two PCs' after the lobby opens."""
        first, second = self._open(), self._open()
        first.aim((LOOPBACK, second.port))
        second.aim((LOOPBACK, first.port))
        return first, second

    def _raw(self) -> socket.socket:
        """A socket that is not one of the two PCs: anyone else on the network."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(sock.close)
        return sock

    def _wait_for(self, port: UdpPort, count: int) -> list[bytes]:
        """The next `count` datagrams, reading once per pass as the loop does once per frame."""
        got: list[bytes] = []
        deadline = time.perf_counter() + WAIT_S
        while len(got) < count and time.perf_counter() < deadline:
            got.extend(port.receive())
            time.sleep(POLL_S)
        return got

    def test_two_aimed_ports_talk_both_ways(self) -> None:
        first, second = self._pair()
        first.send(b"command")
        second.send(b"state")
        self.assertEqual(self._wait_for(second, 1), [b"command"])
        self.assertEqual(self._wait_for(first, 1), [b"state"])

    def test_a_read_with_nothing_there_returns_at_once(self) -> None:
        first, _ = self._pair()
        self.assertEqual(first.receive(), [])

    def test_a_datagram_from_anyone_else_is_thrown_away(self) -> None:
        first, second = self._pair()
        self._raw().sendto(b"stranger", (LOOPBACK, first.port))
        second.send(b"peer")
        self.assertEqual(self._wait_for(first, 1), [b"peer"])
        self.assertEqual(first.strangers, 1)

    def test_one_read_takes_at_most_its_cap_and_leaves_the_rest_for_the_next(self) -> None:
        first, second = self._pair()
        for index in range(MAX_READ_PER_FRAME + EXTRA):
            second.send(bytes([index]))
        time.sleep(SETTLE_S)
        self.assertEqual(len(first.receive()), MAX_READ_PER_FRAME)
        rest = [bytes([index]) for index in range(MAX_READ_PER_FRAME, MAX_READ_PER_FRAME + EXTRA)]
        self.assertEqual(self._wait_for(first, EXTRA), rest)

    def test_a_send_to_a_closed_port_does_not_stop_the_reads(self) -> None:
        first, second = self._pair()
        gone = second.port
        second.close()
        first.send(b"to nobody")  # on Windows, the next read reports that nobody was there
        time.sleep(SETTLE_S)
        back = self._raw()
        back.bind((LOOPBACK, gone))  # the other PC opens the same port again
        back.sendto(b"back", (LOOPBACK, first.port))
        self.assertEqual(self._wait_for(first, 1), [b"back"])
        if sys.platform == "win32":  # elsewhere the system tells an unconnected socket nothing
            self.assertEqual(first.resets, 1)

    @unittest.skipUnless(sys.platform == "win32", "elsewhere the system cuts the datagram short instead")
    def test_a_datagram_too_big_to_be_ours_is_thrown_away(self) -> None:
        first, second = self._pair()
        second.send(bytes(MAX_DATAGRAM + 1))
        second.send(b"next")
        self.assertEqual(self._wait_for(first, 1), [b"next"])
        self.assertEqual(first.dropped, 1)

    def test_a_read_that_fails_for_another_reason_ends_the_frames_reads(self) -> None:
        sock = _FailsReads()
        port = UdpPort(sock)
        self.addCleanup(port.close)
        self.assertEqual(port.receive(), [])
        self.assertEqual((sock.reads, port.read_failures, port.dropped), (1, 1, 0))  # one try, not MAX_READ_PER_FRAME

    @unittest.skipIf(sys.platform == "darwin", "macOS answers only on 127.0.0.1 unless told otherwise")
    def test_a_port_opened_on_one_of_the_pcs_ips_sends_from_it(self) -> None:
        port = open_port(OTHER_LOOPBACK)
        self.addCleanup(port.close)
        other = self._raw()
        other.bind((LOOPBACK, ANY_PORT))
        other.settimeout(WAIT_S)
        port.aim(other.getsockname())
        port.send(b"state")
        _, source = other.recvfrom(MAX_DATAGRAM)
        self.assertEqual(source, (OTHER_LOOPBACK, port.port))  # on every card, the system would pick LOOPBACK

    def test_a_send_the_system_refuses_is_lost_like_any_datagram(self) -> None:
        port = UdpPort(_RefusesSends())
        self.addCleanup(port.close)
        port.aim((LOOPBACK, port.port))
        port.send(b"lost")
        self.assertEqual(port.send_failures, 1)

    def test_a_port_not_yet_aimed_cannot_send(self) -> None:
        with self.assertRaises(RuntimeError):
            self._open().send(b"to whom?")

    def test_a_closed_port_reads_nothing(self) -> None:
        port = self._open()
        port.close()
        self.assertEqual(port.receive(), [])

    def test_the_system_gives_a_port_the_lobby_can_tell_the_other_pc(self) -> None:
        port = self._open()
        self.assertTrue(MIN_PORT <= port.port <= MAX_PORT)
        self.assertFalse(port.closed)

    def test_two_ports_open_at_once_have_different_numbers(self) -> None:
        self.assertNotEqual(self._open().port, self._open().port)

    def test_closing_gives_the_port_back_to_the_system(self) -> None:
        port = self._open()
        port.close()
        self.assertTrue(port.closed)
        again = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(again.close)
        again.bind((ANY_ADDRESS, port.port))  # OSError here if the port were still taken

    def test_closing_twice_is_safe(self) -> None:
        port = self._open()
        port.close()
        port.close()


if __name__ == "__main__":
    unittest.main()
