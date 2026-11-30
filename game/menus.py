"""Main menu, stage select, settings and key binding screens."""

import os

import pygame

from . import backdrops, colors, config as C, render, settings, sim, sprites, text, version
from .filepicker import FilePicker
from .levels import LEVELS

GOLD = (255, 214, 64)
CREAM = (250, 240, 220)
DIM = (176, 160, 190)
# Keys the game keeps for itself: menus, music and full screen.
RESERVED_KEYS = (pygame.K_ESCAPE, pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8,
                 pygame.K_F11)

def backdrop(surface):
    surface.fill((44, 30, 62))
    for x in range(-C.HEIGHT, C.WIDTH, 48):
        pygame.draw.line(surface, (54, 38, 74), (x, C.HEIGHT), (x + C.HEIGHT, 0), 18)


class MuteButton:
    """A speaker in the corner. While music plays it shows the mute icon (a
    speaker with a cross); click it to mute, and it turns into the volume icon
    (a speaker with sound waves) to bring the music back."""

    def __init__(self, app, center=(C.WIDTH - 24, 22)):
        self.app = app
        self.rect = pygame.Rect(0, 0, 32, 28)
        self.rect.center = center
        self.hover = False

    def handle(self, event):
        """True if the event was a click on the button."""
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            pos = self.app.to_canvas(event.pos)
            self.hover = self.rect.collidepoint(pos)
            if self.hover and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                muted = self.app.audio.toggle_mute()
                self.app.toast("Music muted" if muted else "Music on")
                return True
        return False

    def draw(self, surface):
        rect = self.rect
        pygame.draw.rect(surface, (30, 16, 32), rect, border_radius=6)
        if self.hover:
            pygame.draw.rect(surface, GOLD, rect, 2, border_radius=6)
        color = GOLD if self.hover else CREAM
        x, y = rect.x + 6, rect.centery
        pygame.draw.rect(surface, color, (x, y - 4, 5, 8))
        pygame.draw.polygon(surface, color, ((x + 4, y - 4), (x + 11, y - 10),
                                             (x + 11, y + 10), (x + 4, y + 4)))
        if self.app.audio.muted:  # the volume icon: waves, click to unmute
            for radius in (5, 9):
                arc = pygame.Rect(0, 0, radius * 2, radius * 2)
                arc.center = (x + 12, y)
                pygame.draw.arc(surface, color, arc, -1.0, 1.0, 2)
        else:  # the mute icon: a cross, click to mute
            pygame.draw.line(surface, color, (x + 15, y - 5), (x + 23, y + 5), 3)
            pygame.draw.line(surface, color, (x + 15, y + 5), (x + 23, y - 5), 3)


class Item:
    def __init__(self, label, action=None, adjust=None):
        self.label = label      # text, or a function that returns text
        self.action = action    # called on Enter or click
        self.adjust = adjust    # called with -1 or +1 on Left/Right

    def text(self):
        return self.label() if callable(self.label) else self.label


class ItemList:
    """A vertical menu driven by keyboard or mouse."""

    def __init__(self, app, items, top, spacing=30, size=28, width=380, center=C.WIDTH // 2):
        self.app, self.items = app, items
        self.top, self.spacing, self.size = top, spacing, size
        self.width = width
        self.center = center
        self.index = 0

    def rect(self, i):
        return pygame.Rect(self.center - self.width // 2,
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
                            self.activate(-1 if pos[0] < self.center else 1)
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


class Splash(Scene):
    """The first thing on screen: MONO BRAWL on a plain page, fading in and
    out, then the main menu. Any key or click skips it."""

    FRAMES = 150
    FADE = 30

    def __init__(self, app):
        super().__init__(app)
        self.frame = 0
        self.mute = MuteButton(app)

    def update(self):
        self.frame += 1
        if self.frame >= self.FRAMES:
            self.app.go(MainMenu(self.app))

    def handle(self, event):
        if self.mute.handle(event):
            return
        if self.frame > 10 and (event.type == pygame.KEYDOWN
                                or event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            self.app.go(MainMenu(self.app))

    def draw(self, surface):
        backdrop(surface)
        shown = min(self.frame, self.FRAMES - self.frame, self.FADE) / self.FADE
        words = text.render("MONO BRAWL", 96, GOLD)
        words.set_alpha(round(255 * max(0.0, shown)))
        surface.blit(words, words.get_rect(center=(C.WIDTH // 2, C.HEIGHT // 2 - 6)))
        self.mute.draw(surface)


HOME_TOP, HOME_SPACING, HOME_WIDTH = 160, 29, 260  # the menu list on the home screen


def home_items(app, items):
    """A menu list placed where the main menu's is."""
    return ItemList(app, items, top=HOME_TOP, spacing=HOME_SPACING, width=HOME_WIDTH)


class ShadowBoxer:
    """A fighter practising in a menu box: punches, kicks, combos, sweeps,
    uppercuts and air attacks, hopping about a little but never leaving the box."""

    ROUTINES = (
        ("punch",), ("punch", "punch"), ("punch", "punch", "roundhouse"), ("kick",),
        ("uppercut",), ("sweep",), ("push",), ("block",), ("guard_up",),
        ("air", "jump_punch"), ("air", "flying_kick"), ("air", "dive_bomb"), ("air",),
    )

    def __init__(self, box, facing, seed=0):
        import random
        self.box, self.facing = box, facing
        self.rng = random.Random(seed)
        self.queue = []
        self.state, self.timer, self.length = "idle", 0, 30
        self.drift, self.target = 0.0, 0.0
        self.lift = 0.0  # height off the floor
        self.air = None  # (height, frames) of the current hop
        self.air_time = 0
        self.drawn = -1

    def next_move(self):
        if not self.queue:
            self.queue = list(self.rng.choice(self.ROUTINES)) + ["idle"]
            self.target = self.rng.uniform(-8, 8)
        move = self.queue.pop(0)
        if move == "idle":
            self.state, self.length = "idle", self.rng.randrange(14, 40)
        elif move == "air":
            self.state, self.length = "jump", 22
            self.air = (self.rng.uniform(34, 52), 22 + 26)
        elif move in ("block", "guard_up"):
            self.state, self.length = move, 32
        else:
            attack = C.ATTACKS[move]
            self.state = move
            self.length = attack["startup"] + attack.get("active", 10) + attack.get("recovery", 12)
            if move in sim.LEAPS or move == "dive_bomb":
                self.length = 26
        self.timer = 0

    def update(self):
        self.timer += 1
        if self.timer >= self.length:
            self.next_move()  # an air attack follows straight on from the hop
        self.drift += (self.target - self.drift) * 0.05
        if self.air:  # a hop: up and back down within the box
            height, frames = self.air
            self.air_time += 1
            elapsed = self.air_time
            t = min(1.0, elapsed / frames)
            if self.state == "dive_bomb" and self.timer > 4:
                self.lift = max(0.0, self.lift - 7)  # the cannonball drops fast
            else:
                self.lift = 4 * height * t * (1 - t)
            if t >= 1 or (self.state == "dive_bomb" and self.lift == 0 and self.timer > 4):
                self.air, self.air_time, self.lift = None, 0, 0.0
        elif self.state == "jump":
            self.state = "idle"

    def draw(self, surface, sprite_set, color):
        state = self.state
        if state == "jump" and self.air and self.lift < 20 and self.air_time > 20:
            state = "fall"
        attack = C.ATTACKS.get(state)
        index = sprites.frame_index(state, self.timer, attack)
        x = self.box.x + 46 + self.drift if self.facing == 1 else self.box.right - 46 + self.drift
        y = self.box.bottom - 12 - self.lift
        surface.set_clip(self.box.inflate(-4, -4))
        sprite_set.draw(surface, 0, state, self.facing, index, x, y, color=color)
        surface.set_clip(None)


class ColorScreen(Scene):
    """Pick your fighter's colour: click a swatch, adjust red/green/blue, or
    type a hex code or a number. Saved straight away."""

    SWATCH = 22

    def __init__(self, app, show=None, leave=None):
        super().__init__(app)
        self.show = show or app.go
        self.leave = leave
        self.frame = 0
        self.typing = None  # (what, text) while typing a number or hex code
        o = app.options

        def channel(name, index):
            return Item(lambda: f"{name}:  < {self.rgb[index]} >", lambda: self.start_typing(index),
                        adjust=lambda step: self.nudge(index, step * 5))
        self.items = ItemList(app, [
            channel("Red", 0), channel("Green", 1), channel("Blue", 2),
            Item(lambda: f"Hex:  {colors.to_hex(self.rgb)}", lambda: self.start_typing("hex")),
            Item("Use the usual colour", self.reset),
            Item("Back", self.back),
        ], top=168, spacing=26, size=22, width=300, center=440)
        self.swatches = [(name, rgb, pygame.Rect(296 + (i % 8) * 37, 72 + (i // 8) * 32,
                                                 self.SWATCH + 8, self.SWATCH))
                         for i, (name, rgb) in enumerate(colors.PRESETS)]
        o.setdefault("fighter_color", "")

    @property
    def rgb(self):
        return colors.parse(self.app.options["fighter_color"]) or sprites.COLORS[0]

    def set(self, rgb):
        self.app.options["fighter_color"] = colors.to_hex(tuple(max(0, min(255, int(v))) for v in rgb))
        settings.save(self.app.options)

    def nudge(self, index, step):
        rgb = list(self.rgb)
        rgb[index] = max(0, min(255, rgb[index] + step))
        self.set(rgb)

    def reset(self):
        self.app.options["fighter_color"] = ""
        settings.save(self.app.options)

    def start_typing(self, what):
        self.typing = (what, "")

    def finish_typing(self):
        what, typed = self.typing
        self.typing = None
        if what == "hex":
            rgb = colors.parse(typed)
            if rgb:
                self.set(rgb)
            else:
                self.app.toast("Type six hex digits, like FF8800")
        elif typed:
            rgb = list(self.rgb)
            rgb[what] = min(255, int(typed))
            self.set(rgb)

    def back(self):
        self.show(SettingsScreen(self.app, self.show, self.leave))

    def update(self):
        self.frame += 1

    def handle(self, event):
        if self.typing:
            if event.type != pygame.KEYDOWN:
                return
            what, typed = self.typing
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.finish_typing()
            elif event.key == pygame.K_ESCAPE:
                self.typing = None
            elif event.key == pygame.K_BACKSPACE:
                self.typing = (what, typed[:-1])
            else:
                char = event.unicode or ""
                allowed = "0123456789abcdefABCDEF#" if what == "hex" else "0123456789"
                limit = 7 if what == "hex" else 3
                if char and char in allowed and len(typed) < limit:
                    self.typing = (what, typed + char)
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.back()
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.app.to_canvas(event.pos)
            for name, rgb, rect in self.swatches:
                if rect.collidepoint(pos):
                    self.set(rgb)
                    self.app.audio.sfx("menu")
                    return
        self.items.handle(event)

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "SETTINGS  >  FIGHTER COLOUR", (C.WIDTH // 2, 30), 34, GOLD)
        # Your fighter, large, on a mid-tone panel so any colour shows.
        panel = pygame.Rect(36, 64, 220, 250)
        pygame.draw.rect(surface, (168, 108, 120), panel, border_radius=10)
        layer = pygame.Surface((180, 140), pygame.SRCALPHA)
        self.app.sprites.draw(layer, 0, "idle", 1, self.frame // 12 % 4, 90, 127, color=self.rgb)
        surface.blit(pygame.transform.scale(layer, (270, 210)), (panel.x - 25, panel.y + 30))
        for name, rgb, rect in self.swatches:
            pygame.draw.rect(surface, (30, 16, 32), rect.inflate(4, 4), border_radius=4)
            pygame.draw.rect(surface, rgb, rect, border_radius=3)
            if rgb == tuple(self.rgb):
                pygame.draw.rect(surface, GOLD, rect.inflate(6, 6), 2, border_radius=5)
        self.items.draw(surface)
        if self.typing:
            what, typed = self.typing
            label = "Hex code" if what == "hex" else ("Red", "Green", "Blue")[what]
            box = pygame.Rect(0, 0, 300, 44)
            box.center = (440, 330)
            pygame.draw.rect(surface, (30, 16, 32), box, border_radius=6)
            text.draw(surface, f"{label}: {typed}_", box.center, 26, GOLD)
            hint = "Type, then Enter. Esc cancels."
        else:
            hint = "Click a colour, use Left/Right, or Enter on a line to type a number."
            text.draw(surface, "Shown to everyone in LAN games too.", (440, 330), 18, DIM)
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 10), 18, DIM)


class Reel:
    """Menu pages change like a slot machine: the old choices spin out of the
    window and the new ones spin in, bouncing to a stop. Going deeper spins one
    way (with a ratchet-and-ding sound), going back spins the other."""

    FRAMES = 18
    WINDOW = pygame.Rect(176, 106, 288, 232)  # the caption and the list

    def __init__(self, app, depth):
        self.app, self.depth = app, depth
        self.start = app.frame_count
        self.previous, self.direction = None, 1
        snapshot = getattr(app, "menu_snapshot", None)
        # Only a page that was on screen a moment ago spins out.
        if snapshot and app.frame_count - snapshot[1] <= 3:
            image, _, old_depth = snapshot
            self.previous = image
            self.direction = -1 if depth < old_depth else 1
            app.audio.sfx("reel_back" if depth < old_depth else "reel")

    @property
    def progress(self):
        return max(0.0, min(1.0, (self.app.frame_count - self.start) / self.FRAMES))

    @staticmethod
    def settle(t):
        """Ease out with a little bounce past the stop, like a reel landing."""
        c = 1.9
        return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

    def draw(self, surface, layer):
        window = self.WINDOW
        image = layer.subsurface(window).copy()
        self.app.menu_snapshot = (image, self.app.frame_count, self.depth)
        t = self.progress
        if t >= 1:
            surface.blit(image, window)
            return
        travel = self.settle(t)
        height = window.h * self.direction
        new_y = window.y - height * (1 - travel)
        old_y = window.y + height * travel
        surface.set_clip(window)
        if t < 0.6:  # motion blur while it spins fast
            ghost = image.copy()
            ghost.set_alpha(80)
            surface.blit(ghost, (window.x, new_y - 18 * self.direction))
        if self.previous is not None:
            surface.blit(self.previous, (window.x, old_y))
        surface.blit(image, (window.x, new_y))
        # The reel's window: darker at the top and bottom edges.
        for band in range(10):
            shade = pygame.Surface((window.w, 3), pygame.SRCALPHA)
            shade.fill((30, 16, 32, 150 - band * 15))
            surface.blit(shade, (window.x, window.y + band * 3))
            surface.blit(shade, (window.x, window.bottom - 3 - band * 3))
        surface.set_clip(None)


def draw_home(surface, app, frame, items, caption, hint=None, reel=None):
    """The main menu's screen: the title, both fighters, a caption saying where
    in the menus you are, and the current list of choices (spinning in on its
    reel when the page has just opened)."""
    backdrop(surface)
    if not getattr(app, "menu_fighters", None):
        app.menu_fighters = [ShadowBoxer(pygame.Rect(40, 140, 130, 170), 1, seed=1),
                             ShadowBoxer(pygame.Rect(470, 140, 130, 170), -1, seed=2)]
    mine = colors.parse(app.options.get("fighter_color", "")) or sprites.COLORS[0]
    for boxer, color in zip(app.menu_fighters, (mine, sprites.COLORS[1])):
        pygame.draw.rect(surface, (168, 108, 120), boxer.box, border_radius=8)
        if boxer.drawn != app.frame_count:  # one step per frame, whichever page draws
            boxer.drawn = app.frame_count
            boxer.update()
        boxer.draw(surface, app.sprites, color)
    text.draw(surface, "MONO BRAWL", (C.WIDTH // 2, 70), 84, GOLD)
    layer = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
    text.draw(layer, caption, (C.WIDTH // 2, 124), 22, CREAM)
    items.draw(layer)
    if reel is not None:
        reel.draw(surface, layer)
    else:
        surface.blit(layer, (0, 0))
    if hint is None:
        track = app.audio.current
        hint = f"Now playing: {track[:40]}   F6 mute  F7 prev  F8 next" if track else \
            "Add your own music in Settings > Audio"
    text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 14), 18, DIM)
    text.draw(surface, "build " + version.BUILD, (C.WIDTH - 6, 6), 16, DIM, anchor="topright")


class MainMenu(Scene):
    def __init__(self, app):
        super().__init__(app)
        from . import cutscene, fight, loading, lobby, studio

        def practice(level):
            """The chosen dialogue scene first, if there is one, then the loading
            screen (with a random backdrop) and the fight."""
            def begin():
                app.go(loading.LoadingScene(
                    app, level, "DOJO",
                    lambda backdrop: fight.PracticeFight(app, level, backdrop)))
            scene = app.scenes.load(app.options["practice_scene"])
            if scene:
                app.go(cutscene.DialogueScene(app, scene, begin))
            else:
                begin()

        versus = Item("LOCAL VERSUS", lambda: app.go(StageSelect(
            app, lambda level: app.go(fight.LocalFight(app, level)))))
        self.reel = Reel(app, 0)
        self.items = home_items(app, ([versus] if C.LOCAL_PLAYERS > 1 else []) + [
            Item("DOJO", lambda: app.go(StageSelect(app, practice))),
            Item("LAN  >", lambda: app.go(lobby.LanMenu(app))),
            Item("STUDIO  >", lambda: app.go(studio.StudioMenu(app))),
            Item("SETTINGS  >", lambda: app.go(SettingsScreen(app))),
            Item("UPDATE", lambda: app.go(UpdateScreen(app))),
            Item("QUIT", app.quit),
        ])
        self.frame = 0

    def update(self):
        self.frame += 1

    def handle(self, event):
        self.items.handle(event)

    def draw(self, surface):
        draw_home(surface, self.app, self.frame, self.items, "MAIN MENU", reel=self.reel)


class UpdateScreen(Scene):
    """Pull the latest version from GitHub, then restart to use it."""

    def __init__(self, app, updater=None):
        super().__init__(app)
        self.updater = updater or version.Updater()
        self.updater.start()
        self.items = ItemList(app, [
            Item(self.main_label, self.main_action),
            Item("BACK", self.back),
        ], top=250, spacing=32, width=320)

    def main_label(self):
        return {"updated": "RESTART NOW", "no_git": "OPEN THE GITHUB PAGE",
                "checking": "CHECKING..."}.get(self.updater.state, "CHECK AGAIN")

    def main_action(self):
        state = self.updater.state
        if state == "updated":
            try:
                version.restart()
            except OSError:
                self.app.toast("Could not restart. Close the game and open it again.")
                return
            self.app.quit()
        elif state == "no_git":
            import webbrowser
            webbrowser.open(version.REPO_URL)
            if self.app.options["fullscreen"]:
                pygame.display.iconify()
        elif state != "checking":
            self.updater.start()

    def back(self):
        self.app.go(MainMenu(self.app))

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.back()
        else:
            self.items.handle(event)

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "UPDATE", (C.WIDTH // 2, 54), 58, GOLD)
        text.draw(surface, f"This copy: build {version.BUILD}", (C.WIDTH // 2, 104), 22, DIM)
        state = self.updater.state
        headline = {"checking": "Checking...", "up_to_date": "Up to date",
                    "updated": "Updated!", "no_git": "Update by hand",
                    "local_changes": "Not updated", "error": "Not updated"}[state]
        text.draw(surface, headline, (C.WIDTH // 2, 150), 40,
                  GOLD if state in ("updated", "up_to_date") else CREAM)
        text.draw(surface, self.updater.detail[:90], (C.WIDTH // 2, 196), 20, CREAM)
        if state == "no_git":
            text.draw(surface, "Download the ZIP again from " + version.REPO_URL,
                      (C.WIDTH // 2, 218), 18, DIM)
        self.items.draw(surface)
        text.draw(surface, "LAN rooms only accept players on the same build.",
                  (C.WIDTH // 2, C.HEIGHT - 14), 18, DIM)


class MenuPage(Scene):
    """A titled list of choices that opens other pages. Esc goes back."""

    def __init__(self, app, title, items, back, hint="", depth=1):
        super().__init__(app)
        self.title, self.back, self.hint = title, back, hint
        self.reel = Reel(app, depth)
        self.items = home_items(app, items + [Item("BACK", back)])
        self.frame = 0

    def update(self):
        self.frame += 1

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.back()
        else:
            self.items.handle(event)

    def draw(self, surface):
        draw_home(surface, self.app, self.frame, self.items, "MAIN MENU  >  " + self.title,
                  self.hint or None, reel=self.reel)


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
    switches screens; leave() is given when there is a fight to go back to.
    Without a category it lists the categories; with one, that page."""

    CATEGORIES = ("DISPLAY", "AUDIO", "MATCH RULES")

    def __init__(self, app, show=None, leave=None, category=None):
        super().__init__(app)
        self.show = show or app.go
        self.leave = leave
        self.category = category
        self.frame = 0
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

        def page(name):
            return lambda: self.show(SettingsScreen(app, self.show, self.leave, name))

        if category is None:
            items = [Item(f"{name}  >", page(name)) for name in self.CATEGORIES]
            items.append(Item("CONTROLS  >",
                              lambda: self.show(ControlsScreen(app, self.show, self.leave))))
            items.append(Item("FIGHTER COLOUR  >",
                              lambda: self.show(ColorScreen(app, self.show, self.leave))))
            items.append(Item("BACK", self.back))
            if leave:  # over a fight: the plain look
                self.items = ItemList(app, items, top=130, spacing=32, width=300)
            else:
                self.items = home_items(app, items)
                self.reel = Reel(app, 1)
            return
        items = {
            "DISPLAY": [flag("Full screen", "fullscreen")],
            "AUDIO": [
                flag("Music", "music_on"),
                Item(lambda: f"Mute music for now:  {'YES' if app.audio.muted else 'NO'}",
                     self.toggle_mute, adjust=lambda _: self.toggle_mute()),
                level("Music volume", "music_volume"),
                level("Gameplay volume", "sfx_volume"),
                flag("Shuffle music", "shuffle"),
                Item(self.track_label, self.toggle_opening, adjust=self.change_track),
                Item("<<  Previous track", lambda: self.change_track(-1)),
                Item("Skip track  >>", lambda: self.change_track(1)),
                Item("Add music files...", self.pick_files),
                Item("Open music folder", self.open_folder),
            ],
            "MATCH RULES": [
                cycle("Rounds to win", "rounds_to_win", (1, 2, 3), ("1", "2", "3")),
                cycle("Round time", "round_seconds", (0, 60, 99), ("NO LIMIT", "60", "99")),
            ],
        }[category]
        self.items = ItemList(app, items + [Item("Back", self.back)],
                              top=74, spacing=24, size=23)

    def toggle_mute(self):
        self.app.audio.toggle_mute()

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
        self.frame += 1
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
        if self.category:
            self.show(SettingsScreen(self.app, self.show, self.leave))
        elif self.leave:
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
        if self.category is None and not self.leave:
            draw_home(surface, self.app, self.frame, self.items, "MAIN MENU  >  SETTINGS",
                      "Pick a category.", reel=self.reel)
            return
        backdrop(surface)
        title = "SETTINGS" if not self.category else f"SETTINGS  >  {self.category}"
        text.draw(surface, title, (C.WIDTH // 2, 30), 38, GOLD)
        self.items.draw(surface)
        hints = {
            None: "Esc returns to the game." if self.leave else "Pick a category.",
            "DISPLAY": "F11 also switches full screen.",
            "AUDIO": f"{len(self.app.audio.tracks)} track(s).  F6 mute, F7 previous, "
                     "F8 next.  Enter on Track: it opens the game.",
            "MATCH RULES": "Changes apply from the next match.",
        }
        hint = "Choose your music in the file window..." if self.picker.busy \
            else hints[self.category]
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class ControlsScreen(Scene):
    """Both players' keys side by side. Pick one and press a new key."""

    RESTORE = len(settings.ACTIONS)
    BACK = RESTORE + 1
    TITLES = {"left": "Move left", "right": "Move right", "jump": "Jump",
              "up": "Up (high guard)", "down": "Duck", "sprint": "Sprint",
              "punch": "Punch", "kick": "Kick", "block": "Block",
              "push": "Push", "grab": "Grab (hold)"}

    def __init__(self, app, show=None, leave=None):
        super().__init__(app)
        self.show = show or app.go
        self.leave = leave
        self.row, self.player = 0, 0
        self.waiting = None  # (player, action) waiting for a new key

    def cell(self, row, player):
        """Where one key is drawn and clicked."""
        left = 232 if C.LOCAL_PLAYERS > 1 else 300
        return pygame.Rect(left + player * 180, 60 + row * 19, 168, 17)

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
        text.draw(surface, "CONTROLS", (C.WIDTH // 2, 22), 36, GOLD)
        for player in range(C.LOCAL_PLAYERS):
            title = f"PLAYER {player + 1} ({C.NAMES[player]})" if C.LOCAL_PLAYERS > 1 \
                else "KEY"
            text.draw(surface, title, (self.cell(0, player).centerx, 46), 20, GOLD)
        keys = self.app.options["keys"]
        for row, action in enumerate(settings.ACTIONS):
            text.draw(surface, self.TITLES[action], (80, self.cell(row, 0).centery), 20,
                      CREAM, anchor="midleft")
            for player in range(C.LOCAL_PLAYERS):
                rect = self.cell(row, player)
                selected = (row, player) == (self.row, self.player)
                pygame.draw.rect(surface, (120, 70, 120) if selected else (66, 46, 88),
                                 rect, border_radius=4)
                waiting = self.waiting == (player, action)
                label = "PRESS A KEY..." if waiting else keys[player][action].upper()
                text.draw(surface, label, rect.center, 18, GOLD if selected else CREAM)
        for row, label in ((self.RESTORE, "Restore default keys"), (self.BACK, "Back")):
            rect = self.button(row)
            if row == self.row:
                pygame.draw.rect(surface, (120, 70, 120), rect, border_radius=4)
            text.draw(surface, label, rect.center, 24, GOLD if row == self.row else CREAM)
        if self.waiting:
            hint = "Press the new key, or Esc to cancel."
        else:
            hint = "Up+Punch uppercut. In the air Duck+Punch/Kick dive bombs. Hold Grab, mash Push to escape."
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
