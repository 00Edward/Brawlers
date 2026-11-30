"""The screens for setting up a LAN game."""

import logging
import time

import pygame

from . import config as C, net, settings, sim, text
from . import room as rooms, version
from .fight import ClientFight, HostFight
from .levels import LEVELS
from .menus import (CREAM, DIM, GOLD, Item, ItemList, MainMenu, MenuPage, Notice, Scene,
                    StageSelect, backdrop, expander)


class RoomLobby(Scene):
    """The host's waiting room: choose the stage and numbers while people join,
    then start."""

    def __init__(self, app, mode, server=None):
        super().__init__(app)
        if server is None:
            server, self.error = rooms.open_server()
        else:
            self.error = ""
        o = app.options
        self.room = rooms.Room(server, mode, fighters=2, size=4 if mode == "spar" else 2,
                               dummies=0, rounds_to_win=o["rounds_to_win"],
                               round_seconds=o["round_seconds"])
        self.handed_over = False
        self.frame = 0
        self.addresses = net.local_addresses()
        room = self.room
        items = [
            Item(lambda: f"Stage:  < {LEVELS[room.level]['name']} >", adjust=self.change_stage),
            Item(lambda: f"Fighters per match:  < {room.fighters} >", adjust=self.change_fighters),
            Item(lambda: f"Room size:  < {room.size} >", adjust=self.change_size),
        ]
        if mode == "spar":
            items.append(Item(lambda: f"Dummies:  < {room.dummies} >", adjust=self.change_dummies))
        items += [Item("START", self.start), Item("CLOSE ROOM", self.leave)]
        self.items = ItemList(app, items, top=96, spacing=28, size=24, width=290, center=166)

    def change_stage(self, step):
        self.room.level = (self.room.level + step) % len(LEVELS)

    def change_fighters(self, step):
        room = self.room
        room.fighters = max(2, min(C.MAX_FIGHTERS, room.fighters + step))
        room.dummies = min(room.dummies, C.MAX_FIGHTERS - 1)
        room.set_size(max(room.size, room.fighters))

    def change_size(self, step):
        room = self.room
        room.set_size(max(room.fighters, max(room.people, room.size + step)))

    def change_dummies(self, step):
        self.room.dummies = max(0, min(C.MAX_FIGHTERS - 1, self.room.dummies + step))

    def start(self):
        if self.error:
            return
        if not self.room.can_start():
            need = "another player" if self.room.mode == "match" else "another player or a dummy"
            self.app.toast(f"Waiting for {need}")
            return
        self.handed_over = True
        self.app.go(HostFight(self.app, self.room))

    def leave(self):
        self.app.go(HostMenu(self.app))

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.leave()
        else:
            self.items.handle(event)

    def update(self):
        self.frame += 1
        if self.error:
            return
        for _ in self.room.poll():
            self.app.toast("A player left the room")
        if self.frame % 15 == 0:
            details, roster = self.room.details(), self.room.roster()
            self.room.broadcast(lambda member: {"t": "lobby", "details": details,
                                                "roster": roster})

    def close(self):
        if not self.handed_over:
            self.room.close()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, f"HOSTING A {self.room.mode.upper()}", (C.WIDTH // 2, 36), 46, GOLD)
        if self.error:
            text.draw(surface, self.error, (C.WIDTH // 2, 170), 24, CREAM)
            text.draw(surface, "Esc to go back", (C.WIDTH // 2, C.HEIGHT - 14), 20, DIM)
            return
        self.items.draw(surface)
        panel = pygame.Rect(330, 74, 290, 200)
        pygame.draw.rect(surface, (30, 16, 32), panel, border_radius=8)
        text.draw(surface, f"IN THE ROOM  {self.room.people}/{self.room.size}",
                  (panel.centerx, panel.top + 16), 22, GOLD)
        for row, (name, role) in enumerate(self.room.roster()[:7]):
            y = panel.top + 42 + row * 22
            text.draw(surface, name, (panel.left + 14, y), 20, CREAM, anchor="midleft")
            text.draw(surface, role, (panel.right - 14, y), 18, DIM, anchor="midright")
        text.draw(surface, "Others join with LAN > JOIN, or by typing:", (C.WIDTH // 2, 292), 20, CREAM)
        text.draw(surface, "   ".join(self.addresses[:3]), (C.WIDTH // 2, 316), 28, GOLD)
        hint = "Spar: no rounds, knockouts are counted." if self.room.mode == "spar" else \
            "Match: rounds and a winner. The winner stays on for the next match."
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class ClientRoom(Scene):
    """A guest waiting in someone's room until the host starts."""

    def __init__(self, app, connection, name):
        super().__init__(app)
        self.connection = connection
        self.name = name
        self.details = {}
        self.roster = []
        self.handed_over = False

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.go(LanMenu(self.app))

    def update(self):
        for message in self.connection.poll():
            kind = message.get("t")
            if kind == "lobby":
                details, roster = message.get("details"), message.get("roster")
                if isinstance(details, dict):
                    self.details = details
                if isinstance(roster, list):
                    self.roster = [(str(r[0])[:16], str(r[1])[:24]) for r in roster[:8]
                                   if isinstance(r, list) and len(r) == 2]
            elif kind == "state":
                try:
                    scene = ClientFight(self.app, self.connection, message)
                except (ValueError, KeyError, TypeError, OverflowError):
                    continue
                self.handed_over = True
                self.app.go(scene)
                return
            elif kind == "bye":
                self.connection.close()
        if self.connection.closed:
            self.app.go(Notice(self.app, "ROOM CLOSED", "The host closed the room."))

    def close(self):
        if not self.handed_over:
            self.connection.send({"t": "bye"})
            self.connection.close()

    def draw(self, surface):
        backdrop(surface)
        mode = str(self.details.get("mode", "ROOM"))
        text.draw(surface, f"IN A {mode}", (C.WIDTH // 2, 40), 46, GOLD)
        text.draw(surface, f"You are {self.name}. Stage: {self.details.get('stage', '-')}",
                  (C.WIDTH // 2, 84), 22, CREAM)
        for row, (name, role) in enumerate(self.roster[:8]):
            y = 118 + row * 24
            text.draw(surface, name, (200, y), 22, GOLD if name == self.name else CREAM,
                      anchor="midleft")
            text.draw(surface, role, (440, y), 20, DIM, anchor="midright")
        dots = "." * (int(time.monotonic() * 2) % 4)
        text.draw(surface, "Waiting for the host to start" + dots, (C.WIDTH // 2, 320), 24, CREAM)
        text.draw(surface, "Esc to leave", (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class JoinScreen(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.address = app.options["last_ip"]
        self.finder = None
        try:
            self.finder = net.Finder()
        except OSError:
            logging.warning("LAN discovery is unavailable", exc_info=True)
        self.hosts = []
        self.connector = None
        self.connection = None
        self.deadline = 0.0
        self.handed_over = False
        self.status = ""
        self.items = None
        self.build_items()

    def build_items(self):
        items = [Item(self.describe(ip, details), lambda ip=ip, port=port: self.connect(ip, port))
                 for ip, port, details in self.hosts[:4]]
        items.append(Item(lambda: f"IP: {self.address}_", self.connect_typed))
        items.append(Item("Back", lambda: self.app.go(LanMenu(self.app))))
        index = self.items.index if self.items else 0
        self.items = ItemList(self.app, items, top=126, size=22, width=600)
        self.items.index = min(index, len(items) - 1)

    @staticmethod
    def describe(ip, details):
        """e.g. 192.168.1.20   SPAR   3/6   ISLAND   IN GAME"""
        parts = [ip]
        if details.get("mode"):
            parts.append(details["mode"])
        if "people" in details and "room" in details:
            full = "  FULL" if details["people"] >= details["room"] else ""
            parts.append(f"{details['people']}/{details['room']} players{full}")
        if details.get("stage"):
            parts.append(details["stage"])
        if details.get("playing"):
            parts.append("IN GAME")
        if details.get("build") and details["build"] != version.BUILD:
            parts.append("UPDATE NEEDED")
        return "   ".join(parts)

    @property
    def busy(self):
        return self.connector is not None or self.connection is not None

    def connect_typed(self):
        if self.address:
            self.app.options["last_ip"] = self.address
            settings.save(self.app.options)
            self.connect(self.address, C.GAME_PORT)
        else:
            self.status = "Type the host's IP address first."

    def connect(self, host, port):
        if not self.busy:
            self.status = f"Connecting to {host}..."
            self.connector = net.Connector(host, port)

    def cancel(self):
        if self.connector:
            self.connector.cancel()
        if self.connection:
            self.connection.close()
        self.connector = self.connection = None

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.busy:
                self.cancel()
                self.status = ""
            else:
                self.app.go(LanMenu(self.app))
            return
        if self.busy:
            return
        if event.type == pygame.KEYDOWN:
            typed = event.unicode
            if typed and (typed.isascii() and typed.isalnum() or typed in ".-"):
                # Letters and digits go into the address box, not the menu.
                if len(self.address) < 64:
                    self.address += typed
                self.items.index = len(self.items.items) - 2
                return
            if event.key == pygame.K_BACKSPACE:
                self.address = self.address[:-1]
                self.items.index = len(self.items.items) - 2
                return
            if event.key == pygame.K_SPACE:
                return
        self.items.handle(event)

    def update(self):
        if self.finder and not self.busy:
            hosts = self.finder.poll()
            if hosts != self.hosts:
                on_box = self.items.index - len(self.hosts[:4])
                self.hosts = hosts
                self.build_items()
                if on_box >= 0:
                    self.items.index = len(hosts[:4]) + on_box
        if self.connector:
            if self.connector.error:
                self.status = f"Could not connect: {self.connector.error}"[:70]
                self.connector = None
            elif self.connector.connection:
                self.connection = self.connector.connection
                self.connector = None
                self.connection.send({"t": "hello", "v": C.PROTOCOL_VERSION,
                                      "build": version.BUILD,
                                      "color": self.app.options["fighter_color"]})
                self.deadline = time.monotonic() + 6
                self.status = "Connected. Waiting for the host..."
        elif self.connection:
            self.wait_for_start()

    def wait_for_start(self):
        for message in self.connection.poll():
            if message.get("t") == "reject":
                self.app.go(Notice(self.app, "COULD NOT JOIN", str(message.get("reason", ""))))
                return
            if message.get("t") == "welcome":
                self.handed_over = True
                self.app.audio.sfx("round")
                self.app.go(ClientRoom(self.app, self.connection,
                                       str(message.get("name", "PLAYER"))[:16]))
                return
        if self.connection.closed or time.monotonic() > self.deadline:
            self.cancel()
            self.status = "The host did not answer."

    def close(self):
        if not self.handed_over:
            self.cancel()
        if self.finder:
            self.finder.close()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "LAN  >  JOIN", (C.WIDTH // 2, 46), 52, GOLD)
        found = "Games found:" if self.hosts else "Searching your network..."
        text.draw(surface, found, (C.WIDTH // 2, 90), 22, DIM)
        self.items.draw(surface)
        text.draw(surface, self.status, (C.WIDTH // 2, 320), 22, CREAM)
        text.draw(surface, "Type the host's IP and press Enter. Esc to go back.",
                  (C.WIDTH // 2, C.HEIGHT - 14), 20, DIM)


class LanMenu(MenuPage):
    """LAN: join someone's room, or host one (HOST drops down SPAR and MATCH)."""

    def __init__(self, app, host_open=False):
        super().__init__(app, "LAN", [
            Item("JOIN", lambda: app.go(JoinScreen(app))),
            expander("HOST", lambda: [
                Item("SPAR", lambda: app.go(RoomLobby(app, "spar"))),
                Item("MATCH", lambda: app.go(RoomLobby(app, "match"))),
            ]),
        ], lambda: app.go(MainMenu(app)), hint=self.hint_line)
        if host_open:  # coming back from a room: HOST is still open
            self.open = 1
            self.rebuild()
            self.items.index = 1

    def hint_line(self):
        if self.open is not None:
            return "Spar: no rounds, knockouts are counted.  Match: rounds and a winner."
        return "Both PCs must be on the same home network."


HostMenu = lambda app: LanMenu(app, host_open=True)  # noqa: E731  (old name, same place)
