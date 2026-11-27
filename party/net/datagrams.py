"""The UDP side of a room (P8 p.11): the port where this PC takes the other PC's datagrams. For now
it only opens and closes with the room, so the lobby has a real port to tell the other PC (ADR
0029); the commands and the states of a match go through it with step 3 of #19."""

import socket

from party.net.link import ANY_ADDRESS

ANY_PORT: int = 0  # the system picks a free port, and the lobby tells the other PC which


class UdpPort:
    """A UDP socket bound to a free port of this PC. UDP has no connection (P8 p.11), so the other
    PC needs only this port's number to send here, and the lobby gives it (ADR 0029)."""

    __slots__ = ("_sock", "port", "closed")

    def __init__(self, sock: socket.socket) -> None:
        """Binds `sock` on every network card. OSError if the system refuses the bind."""
        self._sock: socket.socket = sock
        sock.bind((ANY_ADDRESS, ANY_PORT))
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False

    def close(self) -> None:
        self.closed = True
        self._sock.close()


def open_port() -> UdpPort:
    """A room's UDP port on a new socket. OSError if the system refuses the socket or the bind."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return UdpPort(sock)
    except OSError:
        sock.close()
        raise
