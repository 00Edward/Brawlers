"""A LAN room: the host plus everyone who joined.

The room decides who fights and who watches. Up to `size` people can be in
it; the first `fighters` in the queue fight and the rest spectate. After a
Match the winner stays on, the people who were waiting come next, and the
losers go to the back of the line. In a Spar the host can rotate the fighters
at any time, and empty fighter places are filled by dummies if the host asked
for them.

Nothing here draws or reads the keyboard, so the tests can run rooms directly.
"""

import logging

from . import colors as palette
from . import config as C, net, sim, version
from .levels import LEVELS

MAX_ROOM = 8
HOST = 0  # the host's member id

# Keys whose quick taps must survive two packets arriving on the same frame.
TAP_BITS = (sim.LEFT | sim.RIGHT | sim.JUMP | sim.UP | sim.DOWN | sim.PUNCH | sim.KICK
            | sim.BLOCK | sim.PUSH | sim.GRAB)


class Member:
    def __init__(self, member_id, name, connection=None):
        self.id = member_id
        self.name = name
        self.connection = connection  # None for the host
        self.mask = 0                  # the latest keys
        self.taps = 0                  # keys pressed since the last frame
        self.color = ""                # "#RRGGBB" they chose, or "" for the default


class Room:
    def __init__(self, server, mode="match", level=0, fighters=2, size=4, dummies=0,
                 rounds_to_win=2, round_seconds=99):
        self.server = server
        self.mode = mode            # "match" or "spar"
        self.level = level
        self.fighters = fighters    # people fighting at once (2-4)
        self.size = size            # people in the room, fighters and spectators
        self.dummies = dummies      # Spar only: extra fighters nobody controls
        self.rounds_to_win, self.round_seconds = rounds_to_win, round_seconds
        self.members = [Member(HOST, "HOST")]
        self.queue = [HOST]         # member ids, in line order: fighters first
        self.lineup = []            # member id fighting as each fighter index
        self.pending = []           # connections that have not said hello yet
        self.next_id = 1
        self.game = 0               # counts matches, so clients notice a new one
        self.playing = False

    # ---------------------------------------------------------------- people
    def member(self, member_id):
        return next((m for m in self.members if m.id == member_id), None)

    def guests(self):
        """Everyone connected over the network (not the host)."""
        return [m for m in self.members if m.connection is not None]

    @property
    def people(self):
        return len(self.members)

    def details(self):
        """What other players' join lists show about this room."""
        return {"mode": self.mode.upper(), "people": self.people, "room": self.size,
                "stage": LEVELS[self.level]["name"], "playing": self.playing,
                "build": version.BUILD}

    def set_size(self, size):
        self.size = max(2, min(MAX_ROOM, size))

    def poll(self):
        """Answer searches, take new people, read everyone's keys. Returns the
        ids of anyone who left."""
        if self.server:
            self.server.answer_discovery(self.details())
            for _ in range(4):
                connection = self.server.accept()
                if not connection:
                    break
                self.pending.append(connection)
        for connection in list(self.pending):
            for message in connection.poll():
                if message.get("t") != "hello":
                    continue
                self.pending.remove(connection)
                self._greet(connection, message)
                break
            if connection.closed and connection in self.pending:
                self.pending.remove(connection)
        left = []
        for member in self.guests():
            for message in member.connection.poll():
                kind = message.get("t")
                if kind == "input" and type(message.get("m")) is int:
                    member.mask = message["m"] & sim.ALL_INPUTS
                    member.taps |= member.mask & TAP_BITS
                elif kind == "bye":
                    member.connection.close()
            if member.connection.closed:
                left.append(member.id)
        for member_id in left:
            self.remove(member_id)
        return left

    def _greet(self, connection, message):
        if message.get("v") != C.PROTOCOL_VERSION or message.get("build") != version.BUILD:
            reason = "Different game version. " + version.UPDATE_HINT
        elif self.people >= self.size:
            reason = "The room is full"
        else:
            reason = None
        if reason:
            connection.send({"t": "reject", "reason": reason})
            connection.close()
            return
        member = Member(self.next_id, f"PLAYER {self.next_id + 1}", connection)
        member.color = palette.clean(message.get("color"))
        self.next_id += 1
        self.members.append(member)
        self.queue.append(member.id)
        connection.send({"t": "welcome", "id": member.id, "name": member.name})
        logging.info("%s joined the room", member.name)

    def remove(self, member_id):
        member = self.member(member_id)
        if not member or member_id == HOST:
            return
        self.members.remove(member)
        self.queue.remove(member_id)
        if member.connection:
            member.connection.close()
        logging.info("%s left the room", member.name)

    def take_input(self, member_id):
        """This frame's keys for a member (a quick tap is never lost)."""
        member = self.member(member_id)
        if not member:
            return 0
        mask = member.mask | member.taps
        member.taps = 0
        return mask

    # --------------------------------------------------------------- fights
    def can_start(self):
        humans = min(self.fighters, self.people)
        extra = self.dummies if self.mode == "spar" else 0
        return humans + extra >= 2

    def new_match(self, backdrop=None):
        """A fresh fight for the first people in the queue."""
        self.lineup = self.queue[:min(self.fighters, self.people)]
        extra = self.dummies if self.mode == "spar" else 0
        count = min(C.MAX_FIGHTERS, len(self.lineup) + extra)
        self.lineup = self.lineup[:count]
        dummies = range(len(self.lineup), count)
        self.game += 1
        self.playing = True
        match = sim.Match(self.level, self.rounds_to_win, self.round_seconds,
                          backdrop=backdrop, fighters=count, mode=self.mode,
                          dummies=dummies)
        for i, member_id in enumerate(self.lineup):
            member = self.member(member_id)
            match.colors[i] = member.color if member else ""
        return match

    def rotate(self, winner_index=None):
        """Change who fights next. After a Match the winner stays on; everyone
        who was waiting comes next and the others go to the back. Without a
        winner (a Spar, or a draw) the waiting people all come in first."""
        fighting = [m for m in self.lineup if m in self.queue]
        waiting = [m for m in self.queue if m not in fighting]
        stay = []
        if winner_index is not None and winner_index < len(self.lineup):
            champion = self.lineup[winner_index]
            if champion in fighting:
                stay = [champion]
                fighting.remove(champion)
        self.queue = stay + waiting + fighting

    def fighter_of(self, member_id):
        """Which fighter a member controls, or None if they are watching."""
        return self.lineup.index(member_id) if member_id in self.lineup else None

    def names(self, match):
        """A label per fighter: the person controlling it, or DUMMY."""
        labels = []
        for i in range(len(match.fighters)):
            if i < len(self.lineup):
                member = self.member(self.lineup[i])
                labels.append(member.name if member else "LEFT")
            else:
                labels.append("DUMMY")
        return labels

    def roster(self):
        """[(name, role)] in line order, for the screens."""
        rows = []
        for place, member_id in enumerate(self.queue):
            member = self.member(member_id)
            if not member:
                continue
            if self.playing and member_id in self.lineup:
                role = "fighting as " + C.NAMES[self.lineup.index(member_id)]
            elif not self.playing and place < self.fighters:
                role = "will fight"
            else:
                role = "watching"
            rows.append((member.name, role))
        return rows

    def broadcast(self, message_for):
        """Send each member (not the host) the message message_for(member)."""
        for member in self.guests():
            member.connection.send(message_for(member))

    def close(self):
        for member in self.guests():
            member.connection.send({"t": "bye"})
            member.connection.close()
        for connection in self.pending:
            connection.close()
        if self.server:
            self.server.close()
            self.server = None


def open_server():
    """A HostServer, or (None, message) if this PC cannot host right now."""
    try:
        return net.HostServer(), ""
    except OSError:
        logging.warning("Could not host", exc_info=True)
        return None, f"Port {C.GAME_PORT} is busy. Is a game already hosting?"
