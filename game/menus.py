"""Main menu, stage select, settings and key binding screens."""

import os

import pygame

from . import backdrops, config as C, render, settings, text
from .filepicker import FilePicker
from .levels import LEVELS

GOLD = (255, 214, 64)
CREAM = (250, 240, 220)
DIM = (176, 160, 190)
RESERVED_KEYS = (pygame.K_ESCAPE, pygame.K_F5, pygame.K_F11)

def backdrop(surface):
    surface.fill((44, 30, 62))
    for x in range(-C.HEIGHT, C.WIDTH, 48):
        pygame.draw.line(surface, (54, 38, 74), (x, C.HEIGHT), (x + C.HEIGHT, 0), 18)


class Item:
    def __init__(self, label, action=None, adjust=None):
        self.label = label      # text, or a function that returns text
        self.action = action    # called on Enter or click
        self.adjust = adjust    # called with -1 or +1 on Left/Right

    def text(self):
        return self.label() if callable(self.label) else self.label


class ItemList:
    """A vertical menu driven by keyboard or mouse."""

    def __init__(self, app, items, top, spacing=30, size=28, width=380):
        self.app, self.items = app, items
        self.top, self.spacing, self.size = top, spacing, size
        self.width = width
        self.index = 0

    def rect(self, i):
        return pygame.Rect(C.WIDTH // 2 - self.width // 2,
                           self.top + i * self.spacing - self.spacing // 2,
                           self.width, self.spacing)

    def move(self, step):
        self.index = (self.index + step) % len(self.items)
        self.app.audio.sfx("menu")

    def activate(self, direction=0):
        item = self.items[self.index]
        if direction and item.adjust:
            item.adjust(direction)
        elif not direction and item.action:
            item.action()
        elif not direction and item.adjust:
            item.adjust(1)
        else:
            return
        self.app.audio.sfx("menu")

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.move(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.move(1)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.activate(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.activate(1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.activate()
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            pos = self.app.to_canvas(event.pos)
            for i in range(len(self.items)):
                if self.rect(i).collidepoint(pos):
                    self.index = i
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        item = self.items[i]
                        if item.action:
                            item.action()
                            self.app.audio.sfx("menu")
                        else:  # click left or right half to lower or raise
                            self.activate(-1 if pos[0] < C.WIDTH // 2 else 1)
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                        self.activate(-1)

    def draw(self, surface):
        for i, item in enumerate(self.items):
            selected = i == self.index
            if selected:
                pygame.draw.rect(surface, (120, 70, 120), self.rect(i).inflate(0, -4), border_radius=4)
            text.draw(surface, item.text(), self.rect(i).center, self.size,
                      GOLD if selected else CREAM)


class Scene:
    def __init__(self, app):
        self.app = app

    def handle(self, event):
        pass

    def update(self):
        pass

    def draw(self, surface):
        pass

    def close(self):
        """Called when the game moves to another scene."""


class MainMenu(Scene):
    def __init__(self, app):
        super().__init__(app)
        from . import cutscene, fight, loading, lobby, studio

        def practice(level):
            """The chosen dialogue scene first, if there is one, then the loading
            screen (with a random backdrop) and the fight."""
            def begin():
                app.go(loading.LoadingScene(
                    app, level, "PRACTICE",
                    lambda backdrop: fight.PracticeFight(app, level, backdrop)))
            scene = app.scenes.load(app.options["practice_scene"])
            if scene:
                app.go(cutscene.DialogueScene(app, scene, begin))
            else:
                begin()

        versus = Item("LOCAL VERSUS", lambda: app.go(StageSelect(
            app, lambda level: app.go(fight.LocalFight(app, level)))))
        self.items = ItemList(app, ([versus] if C.LOCAL_PLAYERS > 1 else []) + [
            Item("PRACTICE", lambda: app.go(StageSelect(app, practice))),
            Item("HOST LAN GAME", lambda: app.go(StageSelect(
                app, lambda level: app.go(lobby.HostLobby(app, level))))),
            Item("JOIN LAN GAME", lambda: app.go(lobby.JoinScreen(app))),
            Item("SCENE STUDIO", lambda: app.go(studio.SceneList(app))),
            Item("SETTINGS", lambda: app.go(SettingsScreen(app))),
            Item("QUIT", app.quit),
        ], top=150, spacing=28, width=260)
        self.frame = 0

    def update(self):
        self.frame += 1

    def handle(self, event):
        self.items.handle(event)

    def draw(self, surface):
        backdrop(surface)
        pygame.draw.rect(surface, (168, 108, 120), (40, 140, 130, 170), border_radius=8)
        pygame.draw.rect(surface, (168, 108, 120), (470, 140, 130, 170), border_radius=8)
        index = self.frame // 12 % 4
        self.app.sprites.draw(surface, 0, "idle", 1, index, 105, 290)
        self.app.sprites.draw(surface, 1, "idle", -1, index, 535, 290)
        text.draw(surface, "MONO BRAWL", (C.WIDTH // 2, 74), 84, GOLD)
        self.items.draw(surface)
        track = self.app.audio.current
        hint = f"Now playing: {track[:44]}  (F5 next)" if track else \
            "Add your own music in Settings"
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 14), 18, DIM)


class StageSelect(Scene):
    def __init__(self, app, chosen):
        super().__init__(app)
        self.chosen = chosen
        self.index = 0
        # The layouts over a sample photo; each fight gets a random one.
        photos = backdrops.names()
        count, gap = len(LEVELS), 24
        width = min(256, (C.WIDTH - 64 - gap * (count - 1)) // count)
        height = width * 9 // 16
        left = (C.WIDTH - (width * count + gap * (count - 1))) // 2
        self.previews = [pygame.transform.smoothscale(
            render.build_stage(i, photos[i * 7 % len(photos)] if photos else None),
            (width, height)) for i in range(count)]
        self.random_note = bool(photos)
        self.rects = [pygame.Rect(left + i * (width + gap), 108, width, height)
                      for i in range(count)]

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.go(MainMenu(self.app))
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                step = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                self.index = (self.index + step) % len(LEVELS)
                self.app.audio.sfx("menu")
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.chosen(self.index)
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            pos = self.app.to_canvas(event.pos)
            for i, rect in enumerate(self.rects):
                if rect.collidepoint(pos):
                    self.index = i
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        self.chosen(i)

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "CHOOSE A STAGE", (C.WIDTH // 2, 54), 52, GOLD)
        for i, (preview, rect) in enumerate(zip(self.previews, self.rects)):
            pygame.draw.rect(surface, GOLD if i == self.index else (90, 70, 100), rect.inflate(10, 10))
            surface.blit(preview, rect)
            text.draw(surface, LEVELS[i]["name"], (rect.centerx, rect.bottom + 24), 30,
                      GOLD if i == self.index else CREAM)
        if self.random_note:
            text.draw(surface, "The background is a random photo every fight",
                      (C.WIDTH // 2, 300), 20, DIM)
        text.draw(surface, "Left/Right to choose, Enter to fight, Esc to go back",
                  (C.WIDTH // 2, C.HEIGHT - 20), 20, DIM)


class SettingsScreen(Scene):
    """Used from the main menu and on top of a running fight. show(scene)
    switches screens; leave() is given when there is a fight to go back to."""

    def __init__(self, app, show=None, leave=None):
        super().__init__(app)
        self.show = show or app.go
        self.leave = leave
        self.picker = FilePicker(app)
        o = app.options

        def flag(label, key):
            return Item(lambda: f"{label}:  {'ON' if o[key] else 'OFF'}",
                        adjust=lambda _: self.set(key, not o[key]))

        def level(label, key):
            return Item(lambda: f"{label}:  < {'|' * o[key]}{'.' * (10 - o[key])}  {o[key] * 10}% >",
                        adjust=lambda d: self.set(key, max(0, min(10, o[key] + d))))

        def cycle(label, key, values, names):
            return Item(lambda: f"{label}:  < {names[values.index(o[key])]} >",
                        adjust=lambda d: self.set(key, values[(values.index(o[key]) + d) % len(values)]))

        self.items = ItemList(app, [
            flag("Full screen", "fullscreen"),
            flag("Music", "music_on"),
            level("Music volume", "music_volume"),
            level("Gameplay volume", "sfx_volume"),
            flag("Shuffle music", "shuffle"),
            Item(self.track_label, self.toggle_opening, adjust=self.change_track),
            Item("<<  Previous track", lambda: self.change_track(-1)),
            Item("Skip track  >>", lambda: self.change_track(1)),
            Item("Add music files...", self.pick_files),
            Item("Open music folder", self.open_folder),
            cycle("Rounds to win", "rounds_to_win", (1, 2, 3), ("1", "2", "3")),
            cycle("Round time", "round_seconds", (0, 60, 99), ("NO LIMIT", "60", "99")),
            Item("Controls (view and change)",
                 lambda: self.show(ControlsScreen(app, self.show, self.leave))),
            Item("Back", self.back),
        ], top=52, spacing=20, size=21)

    def set(self, key, value):
        self.app.options[key] = value
        settings.save(self.app.options)
        if key == "fullscreen":
            self.app.open_window()
        else:
            self.app.audio.apply()

    def track_label(self):
        sound = self.app.audio
        if not sound.tracks:
            return "Track:  no music added yet"
        name = sound.current or "-"
        star = "  (opens game)" if name == self.app.options["opening_track"] else ""
        return f"Track:  < {os.path.splitext(name)[0][:24]} >{star}"

    def toggle_opening(self):
        """Enter on the Track line: this track always plays first at launch."""
        options, current = self.app.options, self.app.audio.current
        if not current:
            self.app.toast("Play a track first")
            return
        if options["opening_track"] == current:
            options["opening_track"] = ""
            self.app.toast("No opening track: music starts in the usual order")
        else:
            options["opening_track"] = current
            self.app.toast(f"{os.path.splitext(current)[0][:30]} will open the game")
        settings.save(options)

    def change_track(self, step):
        sound = self.app.audio
        sound.rescan()
        if not sound.tracks:
            self.app.toast("No music added yet")
            return
        if not self.app.options["music_on"]:
            self.app.toast("Music is off")
            return
        if step < 0:
            sound.previous()
        else:
            sound.next()
        if sound.current:
            self.app.toast(f"Now playing: {os.path.splitext(sound.current)[0][:40]}")

    def pick_files(self):
        self.picker.open("Choose music", self.app.add_music, many=True)

    def update(self):
        self.picker.update()

    def open_folder(self):
        try:
            os.makedirs(C.MUSIC_DIR, exist_ok=True)
            os.startfile(C.MUSIC_DIR)
            if self.app.options["fullscreen"]:
                pygame.display.iconify()
        except (AttributeError, OSError):
            self.app.toast(f"Put music in: {C.MUSIC_DIR}")

    def back(self):
        if self.leave:
            self.leave()
        else:
            self.app.go(MainMenu(self.app))

    def handle(self, event):
        if self.picker.busy:
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.back()
        else:
            self.items.handle(event)

    def close(self):
        self.picker.close()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "SETTINGS", (C.WIDTH // 2, 22), 38, GOLD)
        self.items.draw(surface)
        hint = "Choose your music in the file window..." if self.picker.busy else \
            f"{len(self.app.audio.tracks)} track(s). In a window you can also drag music files onto the game."
        if self.leave and not self.picker.busy:
            hint = "Esc returns to the game. Round rules apply from the next match."
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class ControlsScreen(Scene):
    """Both players' keys side by side. Pick one and press a new key."""

    RESTORE = len(settings.ACTIONS)
    BACK = RESTORE + 1
    TITLES = {"left": "Move left", "right": "Move right", "up": "Jump",
              "down": "Duck", "sprint": "Sprint", "punch": "Punch",
              "kick": "Kick", "block": "Block"}

    def __init__(self, app, show=None, leave=None):
        super().__init__(app)
        self.show = show or app.go
        self.leave = leave
        self.row, self.player = 0, 0
        self.waiting = None  # (player, action) waiting for a new key

    def cell(self, row, player):
        """Where one key is drawn and clicked."""
        left = 232 if C.LOCAL_PLAYERS > 1 else 300
        return pygame.Rect(left + player * 180, 76 + row * 24, 168, 22)

    def button(self, row):
        return pygame.Rect(C.WIDTH // 2 - 120, 274 + (row - self.RESTORE) * 26, 240, 24)

    def bind(self, key):
        """Give the waiting action this key. Whoever had it gets the old one."""
        name = pygame.key.name(key)
        if not name or key in RESERVED_KEYS:
            self.app.toast("That key cannot be used")
            return
        player, action = self.waiting
        keys = self.app.options["keys"]
        old = keys[player][action]
        for bindings in keys[:C.LOCAL_PLAYERS]:
            for other, current in bindings.items():
                if current == name:
                    bindings[other] = old
        keys[player][action] = name
        settings.save(self.app.options)

    def restore(self):
        self.app.options["keys"] = settings.defaults()["keys"]
        settings.save(self.app.options)
        self.app.toast("Default keys restored")

    def back(self):
        self.show(SettingsScreen(self.app, self.show, self.leave))

    def activate(self):
        self.app.audio.sfx("menu")
        if self.row == self.RESTORE:
            self.restore()
        elif self.row == self.BACK:
            self.back()
        else:
            self.waiting = (self.player, settings.ACTIONS[self.row])

    def target_at(self, pos):
        """(row, player) under the mouse, or None."""
        for row in range(len(settings.ACTIONS)):
            for player in range(C.LOCAL_PLAYERS):
                if self.cell(row, player).collidepoint(pos):
                    return row, player
        for row in (self.RESTORE, self.BACK):
            if self.button(row).collidepoint(pos):
                return row, self.player
        return None

    def handle(self, event):
        if self.waiting:
            if event.type == pygame.KEYDOWN:
                if event.key != pygame.K_ESCAPE:
                    self.bind(event.key)
                self.waiting = None
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.back()
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.row = (self.row - 1) % (self.BACK + 1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.row = (self.row + 1) % (self.BACK + 1)
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                self.player = (self.player + 1) % C.LOCAL_PLAYERS
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.activate()
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            target = self.target_at(self.app.to_canvas(event.pos))
            if target:
                self.row, self.player = target
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.activate()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "CONTROLS", (C.WIDTH // 2, 24), 40, GOLD)
        for player in range(C.LOCAL_PLAYERS):
            title = f"PLAYER {player + 1} ({C.NAMES[player]})" if C.LOCAL_PLAYERS > 1 \
                else "KEY"
            text.draw(surface, title, (self.cell(0, player).centerx, 60), 22, GOLD)
        keys = self.app.options["keys"]
        for row, action in enumerate(settings.ACTIONS):
            text.draw(surface, self.TITLES[action], (80, self.cell(row, 0).centery), 24,
                      CREAM, anchor="midleft")
            for player in range(C.LOCAL_PLAYERS):
                rect = self.cell(row, player)
                selected = (row, player) == (self.row, self.player)
                pygame.draw.rect(surface, (120, 70, 120) if selected else (66, 46, 88),
                                 rect, border_radius=4)
                waiting = self.waiting == (player, action)
                label = "PRESS A KEY..." if waiting else keys[player][action].upper()
                text.draw(surface, label, rect.center, 22, GOLD if selected else CREAM)
        for row, label in ((self.RESTORE, "Restore default keys"), (self.BACK, "Back")):
            rect = self.button(row)
            if row == self.row:
                pygame.draw.rect(surface, (120, 70, 120), rect, border_radius=4)
            text.draw(surface, label, rect.center, 24, GOLD if row == self.row else CREAM)
        if self.waiting:
            hint = "Press the new key, or Esc to cancel."
        else:
            hint = "Click to change. Duck + Kick sweeps. Double-tap: left/right dash, duck drops."
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class Notice(Scene):
    """A message with a way back to the main menu."""

    def __init__(self, app, title, detail=""):
        super().__init__(app)
        self.title, self.detail = title, detail
        self.items = ItemList(app, [Item("Main menu", lambda: app.go(MainMenu(app)))], top=250)

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.go(MainMenu(self.app))
        else:
            self.items.handle(event)

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, self.title, (C.WIDTH // 2, 120), 44, GOLD)
        text.draw(surface, self.detail[:80], (C.WIDTH // 2, 170), 22, CREAM)
        self.items.draw(surface)
