import socket
import unittest

from party.net.datagrams import UdpPort, open_port
from party.net.link import ANY_ADDRESS
from party.net.lobby import MAX_PORT, MIN_PORT


class UdpPortTest(unittest.TestCase):
    """With real sockets: what the system does with a port is what this file is about."""

    def _open(self) -> UdpPort:
        port = open_port()
        self.addCleanup(port.close)
        return port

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
