"""The lobby's TCP connection (P8 pp.14-17; P8 Expanded pp.23-25): a thread waits on the socket,
so the game loop never does, and hands what arrives to the loop through a queue (P7 Expanded
pp.22 and 27; Event Queue, P4 pp.34-35). The host waits for its guest with a listening socket read
once per frame (ADR 0029)."""

import queue
import socket
import sys
import threading

from party.net.lobby import LinkEvent, Message, MessageReader, pack

LOBBY_PORT: int = 50001  # the host listens here; the room's announcement carries no port (ADR 0029)
ANY_ADDRESS: str = ""  # listen on every network card, as the rooms do
BACKLOG: int = 1  # connections the system holds before the accept: one guest per room
CONNECT_TIMEOUT_S: float = 5.0  # a host gone from the network never answers; a refusal came in 2 s on Windows
RECV_SIZE: int = 4096  # bytes per recv; a lobby message has at most 8
CLOSE_WAIT_S: float = 0.1  # how long `close` waits for the thread; it ended in 0.5 ms on Windows
# A peer that follows the rules leaves at most 5 items between two frames, all on the guest's side:
# the host's yes, the start, the host's yes to the rematch, a leave and the end. Above this, it is
# flooding, and the link ends.
MAX_QUEUED: int = 16
# Linux and macOS keep a closed room's port taken for a while (TIME_WAIT), and SO_REUSEADDR lets a
# new room bind it at once. On Windows the same option let a second game listen on the same port
# (measured), and the port came back at once without it.
REUSE_ADDRESS: bool = sys.platform != "win32"


class TcpLink:
    """One TCP connection to the other PC. Every call that can wait runs in the link's thread: the
    guest's connect, which took 2 s to be refused on Windows, and each recv, which waits until the
    other side says something. The loop's thread only sends, and drains the queue once per frame.
    The socket is the one thing the two threads share. Once connected, a few bytes go into the
    system's buffer at once, with the connect's deadline or without it (a few microseconds, both
    measured); a send while the connect is under way waits for that deadline, 5 s (measured), so
    the lobby sends nothing before CONNECTED. `queue.SimpleQueue` is safe between threads, and the
    thread touches nothing else of the game, so there is no lock. The thread is a daemon: one that
    is still waiting never keeps the game from closing."""

    __slots__ = ("_sock", "_inbox", "_items", "_thread", "peer_ip", "local_ip")

    def __init__(self, sock: socket.socket, address: tuple[str, int], connected: bool = False) -> None:
        """`address` is the other PC's. With `connected`, `sock` is already connected there, as the
        host's accepted socket is. Otherwise the thread first connects it, as the guest does, and
        reports how it went."""
        self.peer_ip: str = address[0]  # the match's datagrams are kept only from there (ADR 0031)
        # This PC's IP on the connection, the one the guest dialled: the host's UDP port binds to it (ADR 0031). The
        # guest's is known only once connected, and it needs none: ANY_ADDRESS, every card.
        self.local_ip: str = sock.getsockname()[0] if connected else ANY_ADDRESS
        self._sock: socket.socket = sock
        self._inbox: queue.SimpleQueue[Message | LinkEvent] = queue.SimpleQueue()
        self._items: list[Message | LinkEvent] = []  # reused by every poll
        to_connect = None if connected else address
        self._thread: threading.Thread = threading.Thread(target=self._run, args=(to_connect,), name="lobby-link", daemon=True)
        self._thread.start()

    @property
    def running(self) -> bool:
        """Whether the thread still reads. After `close` it does not."""
        return self._thread.is_alive()

    def send(self, message: Message) -> None:
        """From the loop's thread. `sendall`, because one `send` may take only part of the bytes.
        OSError if the connection fell."""
        self._sock.sendall(pack(message))

    def poll(self) -> list[Message | LinkEvent]:
        """What the thread queued before this call, oldest first: the queue keeps the stream's
        order. The list is reused on the next poll."""
        items = self._items
        items.clear()
        for _ in range(self._inbox.qsize()):  # only this thread takes, so they are all still there
            items.append(self._inbox.get_nowait())
        return items

    def close(self) -> None:
        """End the connection, from the loop's thread. The shutdown makes the other side read the
        end of the stream and the thread's recv return at once. Before the guest is connected there
        is nothing to shut down, and the close alone makes its connect fail at once. Both measured
        on Windows."""
        try:
            self._sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # not connected yet, or the connection already fell: the close is all that is left
        self._sock.close()
        self._thread.join(CLOSE_WAIT_S)

    def _run(self, address: tuple[str, int] | None) -> None:
        """The thread: connect if asked to, then read until the stream ends. It only puts things in
        the queue, whole messages and the link's events, in the order they happened, and never more
        than MAX_QUEUED at once (P8 Expanded p.28: "Bound receive and send queues")."""
        if address is not None:
            try:
                self._sock.settimeout(CONNECT_TIMEOUT_S)  # fails too if `close` came first
                self._sock.connect(address)  # blocks until accepted (P8 p.17)
                self._sock.settimeout(None)  # from now on each recv waits as long as it takes
            except OSError:  # refused, no answer in time, or closed by `close` meanwhile
                self._inbox.put(LinkEvent.REFUSED)
                return
            self._inbox.put(LinkEvent.CONNECTED)
        reader = MessageReader()
        buffer = bytearray(RECV_SIZE)  # reused by every recv
        while True:
            try:
                size = self._sock.recv_into(buffer)
            except OSError:  # closed by `close`, or the network fell
                break
            if size == 0:  # the other side closed: the end of the stream (P8 p.16, "if not data")
                break
            try:
                messages = reader.feed(memoryview(buffer)[:size])
            except ValueError:  # a message from no version of this game: the rest cannot be read
                break
            if self._inbox.qsize() + len(messages) > MAX_QUEUED:
                break  # more than the game ever sends between two frames: drop them and end
            for message in messages:
                self._inbox.put(message)
        self._inbox.put(LinkEvent.CLOSED)


class LobbyListener:
    """Host side: the socket that waits for the guest (bind, listen and accept, P8 Expanded p.24).
    It does not block, and the room's screen reads it once per frame, like the rooms (ADR 0028):
    an accept has nothing to wait for once a guest is there. One guest per room: after the first,
    it stops listening, and the next guest's connect is refused."""

    __slots__ = ("_sock", "port", "closed")

    def __init__(self, sock: socket.socket, port: int) -> None:
        """Listens on `port` of every network card; port 0 lets the system choose, as the tests do.
        OSError if the port is taken, as by a second game hosting on the same PC."""
        self._sock: socket.socket = sock
        if REUSE_ADDRESS:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # before the bind, or it counts for nothing
        sock.bind((ANY_ADDRESS, port))
        sock.listen(BACKLOG)
        sock.setblocking(False)
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False

    def accept(self) -> TcpLink | None:
        """The guest's connection, if one arrived since the last frame; the listener then closes."""
        if self.closed:
            return None
        try:
            conn, address = self._sock.accept()
        except (BlockingIOError, ConnectionError):
            return None  # nobody yet, or a caller gone before the accept: the room keeps listening
        conn.setblocking(True)  # Windows hands it over without blocking, like the listener, though Python says it blocks
        self.close()
        return TcpLink(conn, address, connected=True)

    def close(self) -> None:
        self.closed = True
        self._sock.close()


def open_listener(port: int = LOBBY_PORT) -> LobbyListener:
    """A host's listener on a new TCP socket. OSError if the port is taken."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        return LobbyListener(sock, port)
    except OSError:
        sock.close()
        raise


def connect(ip: str, port: int = LOBBY_PORT) -> TcpLink:
    """A guest's link to the host at `ip`. Returns at once: the thread connects, and the link
    reports CONNECTED or REFUSED."""
    return TcpLink(socket.socket(socket.AF_INET, socket.SOCK_STREAM), (ip, port))
