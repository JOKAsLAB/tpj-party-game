"""Throwaway network probe for M0.

Answers one question: on this network, can two PCs find each other over
multicast and talk over TCP and UDP, and with what UDP round-trip time?
Prototype: the game never imports it, and M2 rewrites the networking
with the engine's rules.

    python net_probe.py host [--iface IP]
    python net_probe.py join [--iface IP] [--host-ip IP]
"""

import argparse
import select
import socket
import statistics
import struct
import time

MCAST_GROUP = "239.255.42.99"  # IPv4 local scope (RFC 2365)
MCAST_PORT = 50000
MCAST_TTL = 1  # announcements never cross a router
ANY_INTERFACE = "0.0.0.0"
TCP_PORT = 50001
UDP_PORT = 50002
MAGIC = b"TPJ0"
PING = struct.Struct("!I")  # sequence number, network byte order
BUFFER_SIZE = 1024
ANNOUNCE_INTERVAL_S = 0.5
DISCOVERY_TIMEOUT_S = 5.0
TCP_TIMEOUT_S = 3.0
PING_COUNT = 100
PING_INTERVAL_S = 1 / 30
PING_TIMEOUT_S = 0.5
QUANTILE_GROUPS = 20  # with 20 groups, the last cut point is the 95th percentile
MS_PER_S = 1000.0


def run_host(iface: str | None) -> None:
    """Announce this PC over multicast, answer TCP hellos and echo UDP pings.

    One thread: select waits on both sockets until the next announcement is due.
    """
    with (
        socket.create_server(("", TCP_PORT)) as listener,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as echo,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as announcer,
    ):
        echo.bind(("", UDP_PORT))
        announcer.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, MCAST_TTL)
        if iface:
            announcer.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(iface))
        print(f"host: announcing on {MCAST_GROUP}:{MCAST_PORT}, TCP {TCP_PORT}, UDP {UDP_PORT}; Ctrl+C stops")
        next_announce = time.perf_counter()
        while True:
            if time.perf_counter() >= next_announce:
                announcer.sendto(MAGIC, (MCAST_GROUP, MCAST_PORT))
                next_announce = time.perf_counter() + ANNOUNCE_INTERVAL_S
            wait_s = max(0.0, next_announce - time.perf_counter())
            readable, _, _ = select.select([listener, echo], [], [], wait_s)
            if listener in readable:
                _answer_hello(listener)
            if echo in readable:
                _echo_ping(echo)


def _answer_hello(listener: socket.socket) -> None:
    """Accept one TCP connection and send the hello back."""
    conn, (ip, _) = listener.accept()
    with conn:
        conn.settimeout(TCP_TIMEOUT_S)
        try:
            hello = _recv_exact(conn, len(MAGIC))
            if hello != MAGIC:
                print(f"host: TCP from {ip} sent {hello!r}, ignored")
                return
            conn.sendall(MAGIC)
            print(f"host: TCP hello from {ip}")
        except OSError as error:
            print(f"host: TCP from {ip} failed ({error})")


def _recv_exact(conn: socket.socket, size: int) -> bytes:
    """Read exactly `size` bytes, or fewer if the peer closes first.

    TCP (P8) is a byte stream: one recv may return only part of a message.
    """
    data = b""
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            break
        data += chunk
    return data


def _echo_ping(sock: socket.socket) -> None:
    """Send a UDP ping back to whoever sent it."""
    try:
        data, address = sock.recvfrom(BUFFER_SIZE)
    except ConnectionResetError:
        # Windows reports here an ICMP "port unreachable": an earlier echo found the join already closed.
        print("host: an echo reached a closed port (the join had finished)")
        return
    sock.sendto(data, address)
    if data == PING.pack(0):
        print(f"host: UDP pings from {address[0]}")


def run_join(iface: str | None, host_ip: str | None) -> None:
    """Find the host, then test TCP and UDP against it, one line per test."""
    if host_ip is None:
        start = time.perf_counter()
        host_ip = _discover(iface)
        if host_ip is None:
            print(
                f"multicast: FAIL, no announcement in {DISCOVERY_TIMEOUT_S:.0f} s"
                " (try --iface, or --host-ip to test TCP and UDP)"
            )
            return
        print(f"multicast: OK, host at {host_ip} after {_ms_since(start):.0f} ms")
    try:
        start = time.perf_counter()
        _say_hello(host_ip)
        print(f"TCP: OK, hello answered in {_ms_since(start):.1f} ms")
    except OSError as error:
        print(f"TCP: FAIL ({error})")
    try:
        rtts_ms = _ping(host_ip)
    except ConnectionResetError:
        print("UDP: FAIL, the host's UDP port is closed (is the host running?)")
        return
    except OSError as error:
        print(f"UDP: FAIL ({error})")
        return
    _report(rtts_ms)


def _discover(iface: str | None) -> str | None:
    """Wait for a host announcement and return the IP it came from.

    Multicast (P8): joining the group asks the network card for the group's
    datagrams. The host's IP comes from the datagram itself, so nobody types IPs.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", MCAST_PORT))  # binding to the group address fails on Windows (WinError 10049)
        membership = socket.inet_aton(MCAST_GROUP) + socket.inet_aton(iface or ANY_INTERFACE)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        deadline = time.perf_counter() + DISCOVERY_TIMEOUT_S
        while (remaining_s := deadline - time.perf_counter()) > 0:
            sock.settimeout(remaining_s)
            try:
                data, (ip, _) = sock.recvfrom(BUFFER_SIZE)
            except TimeoutError:
                return None
            if data == MAGIC:
                return ip
    return None


def _say_hello(host_ip: str) -> None:
    """Open a TCP connection, send the hello and wait for it to come back."""
    with socket.create_connection((host_ip, TCP_PORT), timeout=TCP_TIMEOUT_S) as conn:
        conn.sendall(MAGIC)
        reply = _recv_exact(conn, len(MAGIC))
    if reply != MAGIC:
        raise ConnectionError(f"unexpected reply {reply!r}")


def _ping(host_ip: str) -> list[float]:
    """Send numbered UDP pings at a steady rate and return the round-trip times, in ms, of those that came back.

    UDP (P8): datagrams can be lost or arrive late, so each ping carries a
    sequence number and late echoes of earlier pings are ignored.
    """
    rtts_ms: list[float] = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for seq in range(PING_COUNT):
            ping = PING.pack(seq)
            sent_at = time.perf_counter()
            sock.sendto(ping, (host_ip, UDP_PORT))
            if _await_echo(sock, ping):
                rtts_ms.append(_ms_since(sent_at))
            time.sleep(max(0.0, sent_at + PING_INTERVAL_S - time.perf_counter()))
    return rtts_ms


def _await_echo(sock: socket.socket, ping: bytes) -> bool:
    """Wait for the echo of this ping, dropping echoes of earlier ones."""
    deadline = time.perf_counter() + PING_TIMEOUT_S
    while (remaining_s := deadline - time.perf_counter()) > 0:
        sock.settimeout(remaining_s)
        try:
            data, _ = sock.recvfrom(BUFFER_SIZE)
        except TimeoutError:
            return False
        if data == ping:
            return True
    return False


def _report(rtts_ms: list[float]) -> None:
    """Print the RTT min, median, p95 and max, and how many pings were lost."""
    lost = PING_COUNT - len(rtts_ms)
    if len(rtts_ms) < 2:
        print(f"UDP: FAIL, {lost} of {PING_COUNT} pings lost")
        return
    ordered = sorted(rtts_ms)
    p95 = statistics.quantiles(ordered, n=QUANTILE_GROUPS)[-1]
    print(
        f"UDP: OK, RTT min {ordered[0]:.1f} / median {statistics.median(ordered):.1f}"
        f" / p95 {p95:.1f} / max {ordered[-1]:.1f} ms, {lost} of {PING_COUNT} lost"
    )


def _ms_since(start: float) -> float:
    return (time.perf_counter() - start) * MS_PER_S


def _local_ips() -> list[str]:
    """IPv4 addresses of this PC's network cards, to pick one for --iface."""
    return socket.gethostbyname_ex(socket.gethostname())[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="M0 network probe (throwaway prototype).")
    parser.add_argument("mode", choices=("host", "join"))
    parser.add_argument("--iface", help="IP of the network card that sends and receives multicast")
    parser.add_argument("--host-ip", help="join only: skip multicast and use this host IP")
    args = parser.parse_args()
    print(f"this PC: {', '.join(_local_ips())}")
    try:
        if args.mode == "host":
            run_host(args.iface)
        else:
            run_join(args.iface, args.host_ip)
    except KeyboardInterrupt:
        print("stopped")
    except OSError as error:
        print(f"{args.mode}: FAIL ({error})")


if __name__ == "__main__":
    main()
