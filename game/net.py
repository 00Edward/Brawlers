"""LAN play. The host runs the fight; the other player sends key presses and
receives the result. Messages are one JSON object per line over TCP. Hosts are
found with a small UDP broadcast.

Only private (home network) addresses are accepted, nothing received is ever
executed, and oversized messages drop the connection.
"""

import ipaddress
import json
import logging
import socket
import threading
import time

from . import config as C

MAX_LINE = 16 * 1024
MAX_BACKLOG = 256 * 1024
TIMEOUT = 6.0
DISCOVER_ASK = b"MONOBRAWL?"
DISCOVER_REPLY = b"MONOBRAWL!"


def is_lan_address(ip):
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


def local_addresses():
    """This computer's network addresses, most likely LAN one first."""
    found = []
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # picks a route; sends nothing
        found.append(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    unique = [ip for ip in dict.fromkeys(found) if not ip.startswith("127.")]
    return unique or ["127.0.0.1"]


class Connection:
    def __init__(self, sock):
        sock.setblocking(False)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = sock
        self.inbox = bytearray()
        self.outbox = bytearray()
        self.closed = False
        self.last_heard = time.monotonic()

    def send(self, message):
        if self.closed:
            return
        self.outbox += json.dumps(message, separators=(",", ":")).encode() + b"\n"
        self.flush()
        if len(self.outbox) > MAX_BACKLOG:
            self.close()

    def flush(self):
        while self.outbox and not self.closed:
            try:
                sent = self.sock.send(self.outbox)
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                self.close()
                return
            del self.outbox[:sent]

    def poll(self):
        """Every complete message that has arrived. Sets closed if the other
        side left, went silent or sent something that is not our protocol."""
        if self.closed:
            return []
        self.flush()
        ended = False
        for _ in range(64):
            try:
                chunk = self.sock.recv(4096)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                ended = True
                break
            if not chunk:
                ended = True
                break
            self.inbox += chunk
            self.last_heard = time.monotonic()
        *lines, rest = self.inbox.split(b"\n")
        self.inbox = bytearray(rest)
        messages = []
        for line in lines:
            try:
                message = json.loads(line) if len(line) <= MAX_LINE else None
            except (ValueError, RecursionError):
                message = None
            if not isinstance(message, dict):
                self.close()
                return messages
            messages.append(message)
        if ended or len(self.inbox) > MAX_LINE or time.monotonic() - self.last_heard > TIMEOUT:
            self.close()
        return messages

    def close(self):
        if not self.closed:
            self.closed = True
            self.sock.close()


class HostServer:
    """Takes connections for a room and answers "is anyone hosting?"
    broadcasts with the room's details."""

    def __init__(self, port=C.GAME_PORT, discovery_port=C.DISCOVERY_PORT):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.listener.bind(("0.0.0.0", port))
            self.listener.listen(8)
        except OSError:
            self.listener.close()
            raise
        self.listener.setblocking(False)
        self.port = self.listener.getsockname()[1]
        self.beacon = None
        beacon = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            beacon.bind(("0.0.0.0", discovery_port))
            beacon.setblocking(False)
            self.beacon = beacon
        except OSError:
            # Joining by typing the IP address still works.
            logging.warning("LAN discovery is unavailable", exc_info=True)
            beacon.close()

    def answer_discovery(self, info=None):
        """info: a small dict about the room (mode, people, room size, stage)
        shown in other players' join lists."""
        if not self.beacon:
            return
        details = dict(info or {}, port=self.port)
        reply = DISCOVER_REPLY + json.dumps(details, separators=(",", ":")).encode()[:400]
        for _ in range(8):
            try:
                data, address = self.beacon.recvfrom(64)
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                continue
            if data == DISCOVER_ASK and is_lan_address(address[0]):
                try:
                    self.beacon.sendto(reply, address)
                except OSError:
                    pass

    def accept(self):
        """A Connection if someone on the LAN just connected, else None."""
        try:
            sock, address = self.listener.accept()
        except OSError:
            return None
        if not is_lan_address(address[0]):
            logging.warning("Refused a connection from outside the local network")
            sock.close()
            return None
        return Connection(sock)

    def close(self):
        self.listener.close()
        if self.beacon:
            self.beacon.close()


def read_details(payload):
    """A host's discovery reply: plain digits (older versions) or JSON. Only
    known, sensible fields are kept. None if it is not a valid reply."""
    if payload.isdigit():
        details = {"port": int(payload)}
    else:
        try:
            details = json.loads(payload)
        except (ValueError, RecursionError):
            return None
        if not isinstance(details, dict):
            return None
    port = details.get("port")
    if type(port) is not int or not 0 < port < 65536:
        return None
    clean = {"port": port}
    for key, kind, limit in (("mode", str, 12), ("stage", str, 20), ("people", int, 99),
                             ("room", int, 99), ("playing", bool, None), ("build", str, 16)):
        value = details.get(key)
        if type(value) is kind:
            if kind is str:
                value = "".join(c for c in value if c.isprintable())[:limit]
            elif kind is int and not 0 <= value <= limit:
                continue
            clean[key] = value
    return clean


class Finder:
    """Looks for hosts on the local network."""

    def __init__(self, discovery_port=C.DISCOVERY_PORT):
        self.port = discovery_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.setblocking(False)
        self.found = {}  # ip -> (port, last seen, room details)
        self.next_ask = 0.0
        targets = ["255.255.255.255", "127.0.0.1"]
        # Also each adapter's own subnet, for PCs with several adapters.
        targets += [ip.rsplit(".", 1)[0] + ".255" for ip in local_addresses()
                    if not ip.startswith("127.")]
        self.targets = list(dict.fromkeys(targets))

    def poll(self):
        """[(ip, port, details)] of hosts heard from in the last few seconds.
        details is a dict that may hold mode, people, room and stage."""
        now = time.monotonic()
        if now >= self.next_ask:
            self.next_ask = now + 1.0
            for target in self.targets:
                try:
                    self.sock.sendto(DISCOVER_ASK, (target, self.port))
                except OSError:
                    pass
        for _ in range(16):
            try:
                data, (ip, _) = self.sock.recvfrom(512)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                continue
            if not data.startswith(DISCOVER_REPLY) or not is_lan_address(ip):
                continue
            details = read_details(data[len(DISCOVER_REPLY):])
            if details is not None:
                self.found[ip] = (details.pop("port"), now, details)
        self.found = {ip: v for ip, v in self.found.items() if now - v[1] < 3.5}
        hosts = [(ip, v[0], v[2]) for ip, v in sorted(self.found.items())]
        # A host on this PC also answers on 127.0.0.1; do not list it twice.
        if len(hosts) > 1:
            hosts = [h for h in hosts if h[0] != "127.0.0.1"]
        return hosts

    def close(self):
        self.sock.close()


class Connector:
    """Connects in the background so the screen keeps drawing."""

    def __init__(self, host, port=C.GAME_PORT):
        self.connection = None
        self.error = None
        self.cancelled = False
        self.lock = threading.Lock()
        threading.Thread(target=self._work, args=(host, port), daemon=True).start()

    def _work(self, host, port):
        try:
            address = socket.gethostbyname(host)
            if not is_lan_address(address):
                raise OSError("That is not a local network address")
            sock = socket.create_connection((address, port), timeout=5)
        except (OSError, UnicodeError) as error:
            self.error = str(error) or "Could not connect"
            return
        with self.lock:
            if self.cancelled:
                sock.close()
            else:
                self.connection = Connection(sock)

    def cancel(self):
        with self.lock:
            self.cancelled = True
            if self.connection:
                self.connection.close()
