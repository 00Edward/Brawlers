"""The fight screens (local, LAN host, LAN client), pause and victory."""

import pygame

from . import backdrops, config as C, controls, loading, render, scenes, sim, text
from .menus import (CREAM, DIM, GOLD, Item, ItemList, MainMenu, Notice, Scene,
                    SettingsScreen, backdrop)

VICTORY_INPUT_DELAY = 60  # so mashed buttons do not skip the victory screen
TAP_BITS = sim.LEFT | sim.RIGHT | sim.UP | sim.DOWN | sim.PUNCH | sim.KICK


class FightScene(Scene):
    labels = C.NAMES
    mode = "VERSUS"         # shown on the loading picture
    picks_backdrop = True   # the LAN client gets the host's instead

    def __init__(self, app, match, reveal=False):
        super().__init__(app)
        self.match = match
        if self.picks_backdrop and match.backdrop is None:
            match.backdrop = backdrops.pick()
        # Frames left of the loading picture fading off (after a LoadingScene).
        self.reveal = loading.FADE_FRAMES if reveal else 0
        self.view = render.MatchView(app.sprites)
        self.paused = False
        self.over_frames = 0
        self.overlay = None  # the settings screens, when opened mid-fight
        self.pause_menu = ItemList(app, [
            Item("Resume", self.resume),
            Item("Settings", self.open_settings),
            Item("Leave match", lambda: app.go(MainMenu(app))),
        ], top=176)
        self.victory_menu = ItemList(app, [
            Item(self.rematch_label, self.rematch),
            Item("Main menu", lambda: app.go(MainMenu(app))),
        ], top=296)
        app.audio.sfx("round")
        app.audio.preload_callouts()

    def resume(self):
        self.paused = False

    def show_overlay(self, scene):
        if self.overlay:
            self.overlay.close()
        self.overlay = scene

    def open_settings(self):
        self.show_overlay(SettingsScreen(self.app, self.show_overlay,
                                         lambda: self.show_overlay(None)))

    def update(self):
        if self.overlay:
            self.overlay.update()
        self.tick()

    def tick(self):
        """One frame of the fight itself."""
        raise NotImplementedError

    def close(self):
        self.show_overlay(None)

    def rematch_label(self):
        return "Rematch"

    def rematch(self):
        raise NotImplementedError

    def new_match(self):
        """A rematch: a fresh random backdrop, and the loading picture again."""
        return sim.Match(self.match.level, self.app.options["rounds_to_win"],
                         self.app.options["round_seconds"], backdrop=backdrops.pick())

    def curtain(self):
        """(progress, opacity) of the loading picture over the fight, or None.
        Versus and LAN: over the first part of round 1's intro, worked out from the
        match itself so both LAN players see the same thing."""
        if self.reveal:
            return 1.0, 255 * self.reveal / loading.FADE_FRAMES
        match = self.match
        if match.practice or match.round != 1 or match.phase != "intro" \
                or match.phase_timer >= loading.CURTAIN_FRAMES:
            return None
        fade_from = loading.CURTAIN_FRAMES - loading.FADE_FRAMES
        t = match.phase_timer
        opacity = 255 if t < fade_from else 255 * (loading.CURTAIN_FRAMES - t) / loading.FADE_FRAMES
        return min(1.0, t / fade_from), opacity

    def show_new_match(self, match):
        self.match = match
        self.view.reset()
        self.over_frames = 0
        self.victory_menu.index = 0
        self.app.audio.sfx("round")

    @property
    def over(self):
        return self.match.phase == "match_over"

    def handle(self, event):
        if self.overlay:
            self.overlay.handle(event)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and not self.over:
            self.paused = not self.paused
            self.pause_menu.index = 0
        elif self.over:
            if self.over_frames >= VICTORY_INPUT_DELAY:
                self.victory_menu.handle(event)
        elif self.paused:
            self.pause_menu.handle(event)

    def local_input(self, player):
        """This frame's keys; nothing while a menu is covering the fight."""
        if self.paused or self.over or self.overlay or player >= C.LOCAL_PLAYERS:
            return 0
        codes = controls.key_codes(self.app.options["keys"], player)
        return controls.read(codes, pygame.key.get_pressed(), self.app.tapped)

    def effects(self, events):
        self.view.add_events(events)
        for name, _, _ in events:
            self.app.audio.sfx(name)
            if name in scenes.CALLOUTS:
                self.app.audio.callout(name)

    def animate(self):
        self.reveal = max(0, self.reveal - 1)
        self.view.update(self.match)
        if self.over:
            self.over_frames += 1
            self.paused = False

    def draw(self, surface):
        if self.overlay:
            self.overlay.draw(surface)
            return
        if self.over and self.over_frames > 20:
            self.draw_victory(surface)
            return
        curtain = self.curtain()
        banner = not self.match.practice
        self.view.draw(surface, self.match, self.labels, banner=banner and not curtain)
        if curtain:
            loading.draw(surface, self.match.backdrop, self.match.level, self.mode,
                         *curtain)
            if banner:  # "ROUND 1" shows on top of the picture
                self.view._banner(surface, self.match)
        if self.paused:
            shade = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
            shade.fill((20, 10, 30, 170))
            surface.blit(shade, (0, 0))
            text.draw(surface, self.pause_title(), (C.WIDTH // 2, 118), 44, GOLD)
            self.pause_menu.draw(surface)
            text.draw(surface, "Force quit: Ctrl + Shift + Q", (C.WIDTH // 2, 300), 20, DIM)

    def pause_title(self):
        return "PAUSED"

    def draw_victory(self, surface):
        winner = self.match.winner if self.match.winner is not None else 0
        loser = 1 - winner
        backdrop(surface)
        # A mid-tone stage so either colour of fighter shows up.
        pygame.draw.rect(surface, (176, 112, 124), (120, 84, 400, 176), border_radius=10)
        pygame.draw.rect(surface, GOLD, (120, 84, 400, 176), 3, border_radius=10)
        text.draw(surface, f"{C.NAMES[winner]} WINS!", (C.WIDTH // 2, 46), 72, GOLD)
        stage = pygame.Surface((200, 130), pygame.SRCALPHA)
        self.app.sprites.draw(stage, winner, "victory", 1, self.over_frames // 20, 100, 127)
        surface.blit(pygame.transform.scale(stage, (260, 169)), (140, 81))
        self.app.sprites.draw(surface, loser, "ko", -1, 1, 440, 244)
        wins = [f.wins for f in self.match.fighters]
        text.draw(surface, f"{C.NAMES[0]}  {wins[0]} - {wins[1]}  {C.NAMES[1]}",
                  (C.WIDTH // 2, 270), 26, CREAM)
        if self.over_frames >= VICTORY_INPUT_DELAY:
            self.victory_menu.draw(surface)
        status = self.victory_status()
        if status:
            text.draw(surface, status, (C.WIDTH // 2, C.HEIGHT - 8), 18, DIM)

    def victory_status(self):
        return ""


class LocalFight(FightScene):
    def __init__(self, app, level):
        super().__init__(app, sim.Match(level, app.options["rounds_to_win"],
                                        app.options["round_seconds"]))

    def rematch(self):
        self.show_new_match(self.new_match())

    def handle(self, event):
        if event.type == pygame.WINDOWFOCUSLOST and not self.over:
            self.paused = True
            self.pause_menu.index = 0
        else:
            super().handle(event)

    def tick(self):
        if not self.paused:
            self.match.step((self.local_input(0), self.local_input(1)))
            self.effects(self.match.events)
            self.animate()


class PracticeFight(LocalFight):
    """Practise against a dummy that stands still and comes back when KO'd."""

    labels = (C.NAMES[0], "DUMMY")
    mode = "PRACTICE"

    def __init__(self, app, level, backdrop=None):
        FightScene.__init__(self, app, sim.Match(level, practice=True, backdrop=backdrop),
                            reveal=backdrop is not None)

    def tick(self):
        if not self.paused:
            self.match.step((self.local_input(0), 0))
            self.effects(self.match.events)
            self.animate()

    def draw(self, surface):
        super().draw(surface)
        if not self.paused and not self.overlay:
            text.draw(surface, "PRACTICE  -  Esc for menu", (C.WIDTH // 2, C.HEIGHT - 12), 20, CREAM)


class NetworkFight(FightScene):
    """Shared by both ends of a LAN game. Pausing only opens a menu; the
    fight itself carries on."""

    mode = "LAN MATCH"

    def __init__(self, app, match, connection):
        super().__init__(app, match)
        self.connection = connection
        self.ready = [False, False]  # who wants a rematch

    def pause_title(self):
        return "MENU (fight continues)"

    def draw(self, surface):
        super().draw(surface)
        if self.overlay and not self.over:
            text.draw(surface, "FIGHT CONTINUES!", (8, 8), 22, GOLD, anchor="topleft")

    def close(self):
        super().close()
        self.connection.send({"t": "bye"})
        self.connection.close()

    def lost(self):
        self.app.go(Notice(self.app, "DISCONNECTED", "The other player left or the network dropped."))


class HostFight(NetworkFight):
    labels = (C.NAMES[0] + " (YOU)", C.NAMES[1])

    def __init__(self, app, level, connection, server):
        super().__init__(app, sim.Match(level, app.options["rounds_to_win"],
                                        app.options["round_seconds"]), connection)
        self.server = server
        self.remote_mask = 0

    def rematch_label(self):
        return "Ready for rematch!" if self.ready[0] else "Rematch"

    def rematch(self):
        self.ready[0] = True

    def victory_status(self):
        if self.ready[0]:
            return "Waiting for the other player..."
        return "The other player wants a rematch!" if self.ready[1] else ""

    def receive(self):
        """The client's keys for this frame."""
        taps = 0
        for message in self.connection.poll():
            if message.get("t") == "input" and isinstance(message.get("m"), int):
                self.remote_mask = message["m"] & sim.ALL_INPUTS
                taps |= self.remote_mask & TAP_BITS
                if self.over and message.get("r") is True:
                    self.ready[1] = True
            elif message.get("t") == "bye":
                self.connection.close()
        return self.remote_mask | taps

    def tick(self):
        remote = self.receive()
        if self.connection.closed:
            self.lost()
            return
        if self.over and all(self.ready):
            self.ready = [False, False]
            self.show_new_match(self.new_match())
        self.match.step((self.local_input(0), remote))
        self.effects(self.match.events)
        self.animate()
        self.connection.send({"t": "state", "s": self.match.snapshot(), "ready": self.ready})

    def close(self):
        super().close()
        self.server.close()


class ClientFight(NetworkFight):
    labels = (C.NAMES[0], C.NAMES[1] + " (YOU)")
    picks_backdrop = False  # the host's choice arrives in every snapshot

    def __init__(self, app, match, connection):
        super().__init__(app, match, connection)
        self.wants_rematch = False

    def rematch_label(self):
        return "Ready for rematch!" if self.wants_rematch else "Rematch"

    def rematch(self):
        self.wants_rematch = True

    def victory_status(self):
        if self.wants_rematch:
            return "Waiting for the host..."
        return "The host wants a rematch!" if self.ready[0] else ""

    def tick(self):
        events = []
        for message in self.connection.poll():
            if message.get("t") == "state":
                was_over = self.over
                try:
                    self.match.apply_snapshot(message["s"])
                except (ValueError, KeyError, TypeError, OverflowError):
                    self.connection.close()
                    break
                events += self.match.events
                ready = message.get("ready")
                if isinstance(ready, list) and len(ready) == 2:
                    self.ready = [bool(r) for r in ready]
                if was_over and not self.over:  # the rematch started
                    self.wants_rematch = False
                    self.show_new_match(self.match)
            elif message.get("t") == "bye":
                self.connection.close()
        if self.connection.closed:
            self.lost()
            return
        # The client has one keyboard, so it always uses the Player 1 keys.
        self.connection.send({"t": "input", "m": self.local_input(0),
                              "r": self.wants_rematch})
        self.effects(events)
        self.animate()
