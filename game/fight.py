"""The fight screens (local, LAN host, LAN client), pause and victory."""

import pygame

from . import backdrops, config as C, controls, loading, render, room as rooms, scenes, sim, text
from .menus import (CREAM, DIM, GOLD, Item, ItemList, MainMenu, Notice, Scene,
                    SettingsScreen, backdrop)

VICTORY_INPUT_DELAY = 60  # so mashed buttons do not skip the victory screen


class FightScene(Scene):
    music_bar = False  # a game screen: no now playing line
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

    def labels(self):
        """The name over each fighter's health bar."""
        return [("DUMMY" if i in self.match.dummies else C.NAMES[i])
                for i in range(len(self.match.fighters))]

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
        if match.free or match.round != 1 or match.phase != "intro" \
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
        banner = not self.match.free
        self.view.draw(surface, self.match, self.labels(), banner=banner and not curtain)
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
        match = self.match
        count = len(match.fighters)
        winner = match.winner if match.winner is not None else 0
        labels = self.labels()
        backdrop(surface)
        # A mid-tone stage so every colour of fighter shows up.
        pygame.draw.rect(surface, (176, 112, 124), (90, 84, 460, 176), border_radius=10)
        pygame.draw.rect(surface, GOLD, (90, 84, 460, 176), 3, border_radius=10)
        text.draw(surface, f"{labels[winner]} WINS!", (C.WIDTH // 2, 46), 64, GOLD)
        stage = pygame.Surface((200, 130), pygame.SRCALPHA)
        self.app.sprites.draw(stage, winner, "victory", 1, self.over_frames // 20, 100, 127,
                              color=match.color(winner))
        surface.blit(pygame.transform.scale(stage, (260, 169)), (96, 81))
        losers = [i for i in range(count) if i != winner]
        for n, loser in enumerate(losers):
            self.app.sprites.draw(surface, loser, "ko", -1, 1, 440 + (n - (len(losers) - 1) / 2) * 56,
                                  244 - n % 2 * 18, color=match.color(loser))
        score = "    ".join(f"{labels[i]} {match.fighters[i].wins}" for i in range(count))
        text.draw(surface, score, (C.WIDTH // 2, 270), 22 if count > 2 else 26, CREAM)
        if self.over_frames >= VICTORY_INPUT_DELAY:
            self.victory_menu.draw(surface)
        status = self.victory_status()
        if status:
            text.draw(surface, status, (C.WIDTH // 2, C.HEIGHT - 8), 18, DIM)

    def victory_status(self):
        return ""


class LocalFight(FightScene):
    def __init__(self, app, level):
        match = sim.Match(level, app.options["rounds_to_win"], app.options["round_seconds"])
        match.colors[0] = app.options["fighter_color"]
        match.colors[1] = app.options.get("fighter_color_2", "")
        super().__init__(app, match)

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

    mode = "DOJO"

    COLOR_KEYS = ("fighter_color", "fighter_color_2", "fighter_color_3", "fighter_color_4")

    def __init__(self, app, level, backdrop=None):
        FightScene.__init__(self, app, self.make_match(app, level, backdrop),
                            reveal=backdrop is not None)
        self.pause_menu = ItemList(app, [
            Item("Resume", self.resume),
            Item(lambda: f"CPUs:  < {app.options.get('cpus', 1)} >",
                 lambda: self.change_cpus(1), adjust=self.change_cpus),
            Item("Settings", self.open_settings),
            Item("Leave match", lambda: app.go(MainMenu(app))),
        ], top=162)

    def make_match(self, app, level, backdrop):
        cpus = app.options.get("cpus", 1)
        match = sim.Match(level, practice=True, backdrop=backdrop, fighters=1 + cpus,
                          dummies=range(1, 1 + cpus))
        for i in range(1 + cpus):
            match.colors[i] = app.options.get(self.COLOR_KEYS[i], "")
        return match

    def change_cpus(self, step):
        """Add or remove CPUs without leaving the Dojo: you stay where you are."""
        from .menus import MAX_CPUS, set_cpus
        before = self.app.options.get("cpus", 1)
        count = max(0, min(MAX_CPUS, before + step))
        if count == before:
            self.app.toast(f"{MAX_CPUS} CPUs at most" if step > 0 else "No CPUs left")
            return
        set_cpus(self.app, count)
        you = self.match.fighters[0]
        match = self.make_match(self.app, self.match.level, self.match.backdrop)
        me = match.fighters[0]
        me.x, me.y, me.facing, me.kos = you.x, you.y, you.facing, you.kos
        me.on_ground = you.on_ground
        self.match = match
        self.view.reset()
        self.app.audio.sfx("round")
        self.app.toast("No CPUs" if not count else f"{count} CPU{'s' if count > 1 else ''}")

    def handle(self, event):
        if event.type == pygame.KEYDOWN and not self.paused and not self.overlay:
            if event.key in (pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.change_cpus(1)
                return
            if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.change_cpus(-1)
                return
        super().handle(event)

    def labels(self):
        return ["YOU", "CPU 1", "CPU 2", "CPU 3"][:len(self.match.fighters)]

    def tick(self):
        if not self.paused:
            self.match.step((self.local_input(0),))
            self.effects(self.match.events)
            self.animate()

    def draw(self, surface):
        super().draw(surface)
        if not self.paused and not self.overlay:
            text.draw(surface, "DOJO  -  + / - add or remove CPUs  -  Esc for menu",
                      (C.WIDTH // 2, C.HEIGHT - 12), 20, CREAM)




class NetworkFight(FightScene):
    """Shared by both ends of a LAN room. The menu never pauses the fight."""

    mode = "LAN"

    def pause_title(self):
        return "MENU (fight continues)"

    def draw(self, surface):
        super().draw(surface)
        if self.overlay and not self.over:
            text.draw(surface, "FIGHT CONTINUES!", (8, 8), 22, GOLD, anchor="topleft")
        elif not self.paused and not self.overlay and self.watching() and not self.over:
            text.draw(surface, self.watch_note(), (C.WIDTH // 2, C.HEIGHT - 12), 20, CREAM)

    def watching(self):
        return False

    def watch_note(self):
        return "SPECTATING"


class HostFight(NetworkFight):
    """The host runs the fight for everyone in the room."""

    def __init__(self, app, room):
        self.room = room
        room.member(rooms.HOST).color = app.options["fighter_color"]
        super().__init__(app, room.new_match(backdrops.pick()))
        self.mode = f"LAN {room.mode.upper()}"
        items = [Item("Resume", self.resume), Item("Settings", self.open_settings)]
        if room.mode == "spar":
            items.append(Item("Rotate fighters", self.rotate))
        items.append(Item("Close room", lambda: app.go(MainMenu(app))))
        self.pause_menu = ItemList(app, items, top=166)
        self.victory_menu = ItemList(app, [
            Item("Next match", self.next_match),
            Item("Close room", lambda: app.go(MainMenu(app))),
        ], top=296)

    def labels(self):
        names = self.room.names(self.match)
        me = self.room.fighter_of(rooms.HOST)
        if me is not None:
            names[me] += " (YOU)"
        return names

    def watching(self):
        return self.room.fighter_of(rooms.HOST) is None

    def watch_note(self):
        return "SPECTATING  -  you are in line for the next match"

    def victory_status(self):
        people = self.room.people
        return f"{people} in the room. The winner stays on; the next in line come in."

    def next_match(self):
        """Winner stays on, the waiting people come in, the rest queue up."""
        self.room.rotate(self.match.winner)
        self.start_fresh()

    def rotate(self):
        self.room.rotate(None)
        self.start_fresh()
        self.paused = False

    def start_fresh(self):
        if not self.room.can_start():
            self.app.toast("Need at least 2 fighters to start")
            return
        self.show_new_match(self.room.new_match(backdrops.pick()))

    def tick(self):
        for member_id in self.room.poll():
            self.app.toast("A player left the room")
        # Anyone who left mid-fight is replaced by a dummy.
        for i, member_id in enumerate(self.room.lineup):
            if self.room.member(member_id) is None and i not in self.match.dummies:
                self.match.dummies = self.match.dummies | {i}
        masks = []
        for member_id in self.room.lineup:
            if member_id == rooms.HOST:
                masks.append(self.local_input(0))
            else:
                masks.append(self.room.take_input(member_id))
        self.match.step(masks)
        self.effects(self.match.events)
        self.animate()
        snapshot = self.match.snapshot()
        names = self.room.names(self.match)
        roster = self.room.roster()
        self.room.broadcast(lambda member: {
            "t": "state", "s": snapshot, "game": self.room.game, "names": names,
            "you": self.room.fighter_of(member.id), "roster": roster})

    def close(self):
        super().close()
        self.room.close()


class ClientFight(NetworkFight):
    """A guest in someone's room: fights when it is their turn, watches otherwise."""

    picks_backdrop = False  # the host's choice arrives in every snapshot

    def __init__(self, app, connection, first_state):
        self.connection = connection
        self.you = None
        self.names = []
        self.roster = []
        self.game = None
        match = sim.Match()
        match.apply_snapshot(first_state["s"])
        super().__init__(app, match)
        self.read_state(first_state)
        self.pause_menu = ItemList(app, [
            Item("Resume", self.resume), Item("Settings", self.open_settings),
            Item("Leave room", lambda: app.go(MainMenu(app))),
        ], top=176)
        self.victory_menu = ItemList(app, [
            Item("Leave room", lambda: app.go(MainMenu(app))),
        ], top=296)

    def read_state(self, message):
        you = message.get("you")
        self.you = you if type(you) is int and 0 <= you < len(self.match.fighters) else None
        names = message.get("names")
        if isinstance(names, list):
            self.names = [str(n)[:16] for n in names[:C.MAX_FIGHTERS]]
        roster = message.get("roster")
        if isinstance(roster, list):
            self.roster = [(str(r[0])[:16], str(r[1])[:24]) for r in roster[:rooms.MAX_ROOM]
                           if isinstance(r, list) and len(r) == 2]
        game = message.get("game")
        if self.game is not None and game != self.game:
            self.show_new_match(self.match)
        self.game = game

    def labels(self):
        names = list(self.names) + [C.NAMES[i] for i in range(len(self.names),
                                                               len(self.match.fighters))]
        names = names[:len(self.match.fighters)]
        if self.you is not None:
            names[self.you] += " (YOU)"
        return names

    def watching(self):
        return self.you is None

    def victory_status(self):
        return "Waiting for the host to start the next match..."

    def tick(self):
        events = []
        for message in self.connection.poll():
            if message.get("t") == "state":
                try:
                    self.match.apply_snapshot(message["s"])
                except (ValueError, KeyError, TypeError, OverflowError):
                    self.connection.close()
                    break
                events += self.match.events
                self.read_state(message)
            elif message.get("t") == "bye":
                self.connection.close()
        if self.connection.closed:
            self.app.go(Notice(self.app, "DISCONNECTED", "The host closed the room or the network dropped."))
            return
        # Everyone uses their own Player 1 keys; spectators send nothing useful.
        mask = self.local_input(0) if self.you is not None else 0
        self.connection.send({"t": "input", "m": mask})
        self.effects(events)
        self.animate()

    def close(self):
        super().close()
        self.connection.send({"t": "bye"})
        self.connection.close()
