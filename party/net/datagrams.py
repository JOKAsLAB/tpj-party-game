"""The UDP side of a room (P8 p.11): the port where this PC takes the other PC's datagrams and sends
its own. It opens with the room, so the lobby has a real port to tell the other PC (ADR 0029), and
a match's commands and states go through it (ADR 0031)."""

import errno
import socket

from party.core.loop import MAX_FRAME_NS, TICK_NS
from party.net.link import ANY_ADDRESS

ANY_PORT: int = 0  # the system picks a free port, and the lobby tells the other PC which
MAX_DATAGRAM: int = 1472  # Ethernet's 1500-byte MTU less the IP and UDP headers (P8 pp.6-7, p.12): ours are far smaller
# Twice the datagrams the longest frame's ticks bring from the other PC: more come only after a long
# stop, and the rest waits in the system's buffer for the next frame, so a flood cannot hold the loop.
MAX_READ_PER_FRAME: int = 2 * MAX_FRAME_NS // TICK_NS


class UdpPort:
    """A UDP socket bound to a free port of this PC. UDP has no connection (P8 p.11), so the other
    PC needs only this port's number to send here, and the lobby gives it (ADR 0029). The socket
    does not block, and the game loop reads it once per frame, a bounded batch before the ticks
    (P8 Expanded p.28), as the rooms are read (ADR 0028): with no thread, nothing is shared
    between threads (ADR 0031). Once aimed at the other PC, it
    sends only there, and keeps only what comes from there: the source of a datagram is the one
    thing that tells the other PC from anyone else on the network. The host's port is bound to the
    IP the guest dialled, so its datagrams leave from the IP the guest keeps them from, even on a
    PC with two network cards on the same network."""

    __slots__ = (
        "_sock", "_peer", "_received", "port", "closed", "strangers", "resets", "dropped", "read_failures",
        "send_failures",
    )

    def __init__(self, sock: socket.socket, ip: str = ANY_ADDRESS) -> None:
        """Binds `sock` on the network card with `ip`, or on every card with ANY_ADDRESS. OSError if
        the system refuses the bind."""
        self._sock: socket.socket = sock
        sock.bind((ip, ANY_PORT))
        sock.setblocking(False)
        self._peer: tuple[str, int] | None = None  # the other PC's IP and UDP port, once the lobby opens
        self._received: list[bytes] = []  # reused by every receive
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False
        self.strangers: int = 0  # datagrams from anywhere but the other PC, thrown away
        self.resets: int = 0  # Windows: a send of ours found no port open at the other end (measured)
        self.dropped: int = 0  # datagrams too big to be this game's, thrown away
        self.read_failures: int = 0  # reads the system refused for any other reason
        self.send_failures: int = 0  # sends the system refused; UDP loses datagrams anyway

    def aim(self, peer: tuple[str, int]) -> None:
        """From now on, send to `peer` and keep only what comes from it."""
        self._peer = peer

    def send(self, datagram: bytes) -> None:
        """One datagram to the other PC. A send the system refuses, as with its buffer full, is
        lost like any other datagram: the next one repeats or replaces it (ADR 0026, ADR 0027).
        RuntimeError before `aim`."""
        if self._peer is None:
            raise RuntimeError("no other PC to send to: aim the port first")
        try:
            self._sock.sendto(datagram, self._peer)
        except OSError:
            self.send_failures += 1

    def receive(self) -> list[bytes]:
        """The other PC's datagrams that arrived since the last call, oldest first, at most
        MAX_READ_PER_FRAME. Each read that finds nothing costs about 1.7 µs on Windows (measured).
        The list is reused on the next call: copy it to keep it."""
        received = self._received
        received.clear()
        if self.closed:
            return received
        for _ in range(MAX_READ_PER_FRAME):
            try:
                data, source = self._sock.recvfrom(MAX_DATAGRAM)
            except BlockingIOError:
                break  # nothing more for now
            except ConnectionResetError:
                # Windows reports here, once per send, that an earlier send of ours found no port at
                # the other end; what comes after still arrives (measured). Silence is what says the
                # other PC is gone (ADR 0031), so this is only counted.
                self.resets += 1
                continue
            except OSError as error:
                if error.errno != errno.EMSGSIZE:
                    # no other failure is expected here, and it may repeat on every read: stop for this frame
                    self.read_failures += 1
                    break
                # Windows (WinError 10040, which Python reports as EMSGSIZE): bigger than MAX_DATAGRAM, and
                # already out of the queue (measured)
                self.dropped += 1
                continue
            if source != self._peer:
                self.strangers += 1
                continue
            received.append(data)
        return received

    def close(self) -> None:
        self.closed = True
        self._sock.close()


def open_port(ip: str = ANY_ADDRESS) -> UdpPort:
    """A room's UDP port on a new socket, on the network card with `ip`, or on every card with
    ANY_ADDRESS. OSError if the system refuses the socket or the bind."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return UdpPort(sock, ip)
    except OSError:
        sock.close()
        raise
