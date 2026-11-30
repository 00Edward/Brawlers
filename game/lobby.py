"""The screens for setting up a LAN game."""

import logging
import time

import pygame

from . import config as C, net, settings, sim, text
from .fight import ClientFight, HostFight
from .menus import (CREAM, DIM, GOLD, Item, ItemList, MainMenu, MenuPage, Notice, Scene,
                    StageSelect, backdrop)


class HostLobby(Scene):
    def __init__(self, app, level, server=None):
        super().__init__(app)
        self.level = level
        self.connection = None
        self.server = server
        self.error = ""
        self.handed_over = False
        if server is None:
            try:
                self.server = net.HostServer()
            except OSError:
                logging.warning("Could not host", exc_info=True)
                self.error = f"Port {C.GAME_PORT} is busy. Is a game already hosting?"
        self.addresses = net.local_addresses()

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE \
                or event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.app.go(MainMenu(self.app))

    def update(self):
        if not self.server:
            return
        self.server.answer_discovery()
        if not self.connection:
            self.connection = self.server.accept()
            return
        for message in self.connection.poll():
            if message.get("t") != "hello":
                continue
            if message.get("v") != C.PROTOCOL_VERSION:
                self.connection.send({"t": "reject", "reason": "Different game version"})
                self.connection.close()
                break
            self.handed_over = True
            self.app.go(HostFight(self.app, self.level, self.connection, self.server))
            return
        if self.connection.closed:
            self.connection = None

    def close(self):
        if not self.handed_over:
            if self.connection:
                self.connection.close()
            if self.server:
                self.server.close()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "HOSTING", (C.WIDTH // 2, 50), 56, GOLD)
        if self.error:
            text.draw(surface, self.error, (C.WIDTH // 2, 170), 24, CREAM)
        else:
            dots = "." * (int(time.monotonic() * 2) % 4)
            text.draw(surface, "Waiting for an opponent" + dots, (C.WIDTH // 2, 110), 28, CREAM)
            text.draw(surface, "On the other PC choose JOIN LAN GAME.", (C.WIDTH // 2, 158), 22, CREAM)
            text.draw(surface, "If this game is not listed there, type:", (C.WIDTH // 2, 180), 22, CREAM)
            for i, ip in enumerate(self.addresses[:3]):
                text.draw(surface, ip, (C.WIDTH // 2, 214 + i * 30), 40, GOLD)
            text.draw(surface, "If Windows asks, allow access on private networks.",
                      (C.WIDTH // 2, 316), 20, DIM)
        text.draw(surface, "Esc to go back", (C.WIDTH // 2, C.HEIGHT - 14), 20, DIM)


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
        items = [Item(f"Join game at {ip}", lambda ip=ip, port=port: self.connect(ip, port))
                 for ip, port in self.hosts[:4]]
        items.append(Item(lambda: f"IP: {self.address}_", self.connect_typed))
        items.append(Item("Back", lambda: self.app.go(MainMenu(self.app))))
        index = self.items.index if self.items else 0
        self.items = ItemList(self.app, items, top=126)
        self.items.index = min(index, len(items) - 1)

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
                self.app.go(MainMenu(self.app))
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
                self.connection.send({"t": "hello", "v": C.PROTOCOL_VERSION})
                self.deadline = time.monotonic() + 6
                self.status = "Connected. Waiting for the host..."
        elif self.connection:
            self.wait_for_start()

    def wait_for_start(self):
        for message in self.connection.poll():
            if message.get("t") == "reject":
                self.app.go(Notice(self.app, "COULD NOT JOIN", str(message.get("reason", ""))))
                return
            if message.get("t") == "state":
                match = sim.Match()
                try:
                    match.apply_snapshot(message["s"])
                except (ValueError, KeyError, TypeError, OverflowError):
                    continue
                self.handed_over = True
                self.app.audio.sfx("round")
                self.app.go(ClientFight(self.app, match, self.connection))
                return
        if self.connection.closed or time.monotonic() > self.deadline:
            self.cancel()
            self.status = "The host did not answer. They may already have an opponent."

    def close(self):
        if not self.handed_over:
            self.cancel()
        if self.finder:
            self.finder.close()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "JOIN LAN GAME", (C.WIDTH // 2, 46), 52, GOLD)
        found = "Games found:" if self.hosts else "Searching your network..."
        text.draw(surface, found, (C.WIDTH // 2, 90), 22, DIM)
        self.items.draw(surface)
        text.draw(surface, self.status, (C.WIDTH // 2, 320), 22, CREAM)
        text.draw(surface, "Type the host's IP and press Enter. Esc to go back.",
                  (C.WIDTH // 2, C.HEIGHT - 14), 20, DIM)


class LanMenu(MenuPage):
    """LAN: join someone's room, or host one."""

    def __init__(self, app):
        super().__init__(app, "LAN", [
            Item("JOIN", lambda: app.go(JoinScreen(app))),
            Item("HOST  >", lambda: app.go(HostMenu(app))),
        ], lambda: app.go(MainMenu(app)),
            hint="Both PCs must be on the same home network.")


class HostMenu(MenuPage):
    """LAN > HOST: a free-for-all Spar or a Match with rounds."""

    def __init__(self, app):
        super().__init__(app, "HOST", [
            Item("SPAR", lambda: app.go(StageSelect(
                app, lambda level: app.go(HostLobby(app, level))))),
            Item("MATCH", lambda: app.go(StageSelect(
                app, lambda level: app.go(HostLobby(app, level))))),
        ], lambda: app.go(LanMenu(app)),
            hint="Spar: no rounds, knockouts are counted.  Match: rounds and a winner.")
