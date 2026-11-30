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


def _icon(surface, kind, rect, color):
    """Little media icons: mute (speaker with a cross), volume (speaker with
    waves), previous and next track."""
    x, y = rect.centerx - 6, rect.centery  # every icon is 12 pixels wide
    if kind in ("mute", "volume"):
        pygame.draw.rect(surface, color, (x, y - 2, 3, 5))
        pygame.draw.polygon(surface, color, ((x + 2, y - 2), (x + 6, y - 6), (x + 6, y + 6), (x + 2, y + 2)))
        if kind == "mute":
            pygame.draw.line(surface, color, (x + 8, y - 3), (x + 11, y + 3), 2)
            pygame.draw.line(surface, color, (x + 8, y + 3), (x + 11, y - 3), 2)
        else:
            arc = pygame.Rect(0, 0, 10, 10)
            arc.center = (x + 6, y)
            pygame.draw.arc(surface, color, arc, -1.0, 1.0, 2)
    else:  # two triangles and a bar, mirrored for previous
        def at(px):
            return x + (px if kind == "next" else 11 - px)
        for left in (0, 5):
            pygame.draw.polygon(surface, color, ((at(left), y - 4), (at(left), y + 4),
                                                 (at(left + 4), y)))
        pygame.draw.line(surface, color, (at(10), y - 4), (at(10), y + 4), 2)


MUSIC_BUTTONS = (("mute", "F6"), ("previous", "F7"), ("next", "F8"))


def draw_music_bar(surface, app):
    """Top left of every screen but the fight: what is playing, and the music
    buttons with their keys. The buttons can be clicked too."""
    track = app.audio.current
    name = os.path.splitext(track)[0][:24] if track else "No music added"
    x, y = 6, 4
    words = ("NOW PLAYING: " + name) if track else name
    label = text.draw(surface, words, (x, y), 16, CREAM if track else DIM, anchor="topleft")
    x = label.right + 10
    rects = {}
    for action, key in MUSIC_BUTTONS:
        kind = ("volume" if app.audio.muted else "mute") if action == "mute" else action
        rect = pygame.Rect(x, y, 20, 14)
        pygame.draw.rect(surface, (30, 16, 32), rect, border_radius=3)
        _icon(surface, kind, rect, GOLD)
        key_rect = text.draw(surface, key, (rect.right + 3, rect.centery), 14, DIM, anchor="midleft")
        rects[action] = rect.union(key_rect)
        x = key_rect.right + 9
    app.music_buttons = rects


class Item:
    def __init__(self, label, action=None, adjust=None, children=None):
        self.label = label      # text, or a function that returns text
        self.action = action    # called on Enter or click
        self.adjust = adjust    # called with -1 or +1 on Left/Right
        self.children = children  # a function giving the choices it drops down
        self.child = False      # shown as a bubble under the choice it came from

    def text(self):
        return self.label() if callable(self.label) else self.label


class ItemList:
    """A vertical menu driven by keyboard or mouse. With wheel=True and more
    choices than fit, it becomes a slot wheel: the chosen line sits in the
    middle at full size, and the lines around it shrink and fade the further
    away they are, rolling up as you move down the list."""

    WHEEL_AFTER = 6  # more choices than this make a wheel
    REACH = 3        # lines shown above and below the chosen one

    def __init__(self, app, items, top, spacing=30, size=28, width=380, center=C.WIDTH // 2,
                 wheel=False):
        self.app, self.items = app, items
        self.top, self.spacing, self.size = top, spacing, size
        self.width = width
        self.center = center
        self.index = 0
        self.wheel = wheel
        self.scroll = 0.0  # where the wheel is turned to (eases toward index)

    @property
    def spinning(self):
        return self.wheel and len(self.items) > self.WHEEL_AFTER

    @property
    def middle(self):
        return self.top + self.spacing * 2.5

    def place(self, i):
        """(centre y, scale, opacity) of line i on the wheel."""
        offset = i - self.scroll
        distance = abs(offset)
        scale = max(0.45, 1 - 0.17 * distance)
        y = self.middle + offset * self.spacing * (1 - 0.06 * min(distance, self.REACH))
        alpha = max(0, min(255, round(255 * (1 - 0.3 * distance))))
        return y, scale, alpha

    def rect(self, i):
        if self.spinning:
            y, scale, _ = self.place(i)
            height = max(8, round(self.spacing * scale))
            return pygame.Rect(self.center - self.width // 2, round(y - height / 2),
                               self.width, height)
        return pygame.Rect(self.center - self.width // 2,
                           self.top + i * self.spacing - self.spacing // 2,
                           self.width, self.spacing)

    def visible(self, i):
        return not self.spinning or abs(i - self.scroll) <= self.REACH + 0.4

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
        elif event.type == pygame.MOUSEWHEEL and self.spinning:
            self.move(-1 if event.y > 0 else 1)
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            pos = self.app.to_canvas(event.pos)
            for i in range(len(self.items)):
                if not self.visible(i) or not self.rect(i).collidepoint(pos):
                    continue
                if self.spinning and event.type == pygame.MOUSEMOTION:
                    break  # the wheel turns by clicking, not by hovering
                if self.spinning and event.type == pygame.MOUSEBUTTONDOWN and i != self.index:
                    self.index = i  # first click turns the wheel to it
                    self.app.audio.sfx("menu")
                    break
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
                break

    def draw(self, surface):
        if not self.spinning:
            for i, item in enumerate(self.items):
                selected = i == self.index
                rect = self.rect(i)
                if item.child:  # a bubble dropped down from the choice above
                    pygame.draw.rect(surface, (120, 70, 120) if selected else (66, 46, 88),
                                     rect.inflate(-24, -6), border_radius=rect.h // 2)
                elif selected:
                    pygame.draw.rect(surface, (120, 70, 120), rect.inflate(0, -4), border_radius=4)
                text.draw(surface, item.text(), rect.center,
                          self.size - 4 if item.child else self.size, GOLD if selected else CREAM)
            return
        # Turn the wheel toward the chosen line; going round the end spins it fully.
        self.scroll += (self.index - self.scroll) * 0.3
        if abs(self.index - self.scroll) < 0.01:
            self.scroll = float(self.index)
        bar = pygame.Rect(self.center - self.width // 2, round(self.middle - self.spacing / 2),
                          self.width, self.spacing)
        pygame.draw.rect(surface, (120, 70, 120), bar.inflate(0, -4), border_radius=4)
        for i, item in enumerate(self.items):
            if not self.visible(i):
                continue
            y, scale, alpha = self.place(i)
            if alpha <= 0:
                continue
            if item.child:  # bubbles under the choice they dropped from
                pill = pygame.Surface((self.width - 24, max(8, round(self.spacing * scale) - 6)),
                                      pygame.SRCALPHA)
                pygame.draw.rect(pill, (66, 46, 88, alpha), pill.get_rect(),
                                 border_radius=pill.get_height() // 2)
                surface.blit(pill, pill.get_rect(center=(self.center, round(y))))
            size = max(10, round((self.size - (3 if item.child else 0)) * scale))
            label = item.text()
            line = pygame.Surface((self.width + 40, size + 8), pygame.SRCALPHA)
            text.draw(line, label, (line.get_width() // 2, line.get_height() // 2), size,
                      GOLD if i == self.index else CREAM)
            line.set_alpha(alpha)
            surface.blit(line, line.get_rect(center=(self.center, round(y))))


class Scene:
    music_bar = True  # the now playing line at the top left; game screens hide it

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
    return ItemList(app, items, top=HOME_TOP, spacing=HOME_SPACING, width=HOME_WIDTH,
                    wheel=True)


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


class Reel:
    """Menu pages change like a slot machine: going deeper, the old choices
    spin down out of the window and the new ones spin in from above, bouncing
    to a stop (with a ratchet-and-ding sound). Going back, the page slides away
    to the left and the one above comes back in from the right."""

    FRAMES = 18
    WINDOW = pygame.Rect(176, 138, 288, 200)  # the list of choices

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
        if self.direction < 0:  # back out: slide left, the page above comes in from the right
            surface.set_clip(window)
            if self.previous is not None:
                surface.blit(self.previous, (window.x - window.w * travel, window.y))
            surface.blit(image, (window.x + window.w * (1 - travel), window.y))
            surface.set_clip(None)
            return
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
    text.draw(surface, caption, (C.WIDTH // 2, 124), 22, CREAM)
    layer = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
    items.draw(layer)
    if reel is not None:
        reel.draw(surface, layer)
    else:
        surface.blit(layer, (0, 0))
    if hint:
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


class HomePage(Scene):
    """A page of choices shown on the main menu screen itself: the caption says
    where you are and the list spins in on the reel. Over a fight (leave given)
    it is drawn plainly so the fight stays in mind.

    A choice with children drops them down as bubbles right below it, and the
    other choices step aside until you go back: Esc, or the BACK line, closes
    the drop-down first and only then leaves the page."""

    def __init__(self, app, caption, items, depth=1, hint="", leave=None, back_label="BACK"):
        super().__init__(app)
        self.caption, self.hint, self.leave = caption, hint, leave
        self.depth = depth
        self.frame = 0
        self.reel = Reel(app, depth)
        self.base = items
        self.open = None  # index in base of the choice whose bubbles are showing
        for i, item in enumerate(items):
            if item.children:
                item.action = lambda i=i: self.toggle(i)
        self.back_item = Item(back_label, self.back)
        if leave:
            self.items = ItemList(app, [], top=110, spacing=30, size=26, width=320)
        else:
            self.items = home_items(app, [])
        self.rebuild()

    # ---- the drop-down
    def rebuild(self):
        if self.open is None:
            self.items.items = self.base + [self.back_item]
        else:
            header = self.base[self.open]
            bubbles = header.children()
            for bubble in bubbles:
                bubble.child = True
            self.items.items = [header] + bubbles + [self.back_item]
        self.items.index = min(self.items.index, len(self.items.items) - 1)

    def toggle(self, i):
        if self.open == i:
            self.close_drop_down()
            return
        self.open = i
        self.reel = Reel(self.app, self.depth + 1)  # spins down, with the reel sound
        self.items.index = 1
        self.items.scroll = 1.0
        self.rebuild()

    def close_drop_down(self):
        index = self.open
        self.open = None
        self.reel = Reel(self.app, self.depth)  # slides back to the left
        self.rebuild()
        self.items.index = index
        self.items.scroll = float(index)

    @property
    def open_name(self):
        if self.open is None:
            return None
        return self.base[self.open].text().replace(">", "").replace("v", "").strip()

    def back(self):
        """Esc and the BACK line: close the drop-down, else leave the page."""
        if self.open is not None:
            self.close_drop_down()
        else:
            self.exit()

    def exit(self):
        raise NotImplementedError

    def capture(self, event):
        """Pages that read typing or a new key take events here first."""
        return False

    def update(self):
        self.frame += 1

    def handle(self, event):
        if self.capture(event):
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.back()
        else:
            self.items.handle(event)

    def hint_text(self):
        return self.hint() if callable(self.hint) else self.hint

    def caption_text(self):
        caption = self.caption() if callable(self.caption) else self.caption
        if self.open is not None:
            caption += "  >  " + self.open_name
        return caption

    def draw(self, surface):
        caption = self.caption_text()
        if self.leave:
            backdrop(surface)
            text.draw(surface, caption, (C.WIDTH // 2, 40), 30, GOLD)
            self.items.draw(surface)
            text.draw(surface, self.hint_text() or "Esc returns to the game.",
                      (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)
        else:
            draw_home(surface, self.app, self.frame, self.items, caption,
                      self.hint_text() or None, reel=self.reel)
        self.draw_extra(surface)

    def draw_extra(self, surface):
        pass


def expander(name, children):
    """A choice that drops its own choices down below it."""
    return Item(name + "  >", children=children)


class MenuPage(HomePage):
    """A page under the main menu with a few choices."""

    def __init__(self, app, title, items, back, hint="", depth=1):
        self._exit = back
        self.title = title
        super().__init__(app, "MAIN MENU  >  " + title, items, depth, hint)

    def exit(self):
        self._exit()


class StageSelect(HomePage):
    """DOJO: pick the stage."""

    def __init__(self, app, chosen):
        self.chosen = chosen
        items = [Item(level["name"], lambda i=i: self.chosen(i)) for i, level in enumerate(LEVELS)]
        super().__init__(app, "MAIN MENU  >  DOJO", items, depth=1,
                         hint="Pick a stage. The background is a random photo every fight.")

    def exit(self):
        self.app.go(MainMenu(self.app))


class UpdateScreen(HomePage):
    """Pull the latest version from GitHub, then restart to use it."""

    HEADLINES = {"checking": "checking...", "up_to_date": "up to date", "updated": "updated!",
                 "no_git": "update by hand", "local_changes": "not updated", "error": "not updated"}

    def __init__(self, app, updater=None):
        self.updater = updater or version.Updater()
        self.updater.start()
        super().__init__(app, lambda: "MAIN MENU  >  UPDATE:  " + self.HEADLINES[self.updater.state],
                         [Item(self.main_label, self.main_action)], depth=1,
                         hint=lambda: self.updater.detail[:90])

    def main_label(self):
        return {"updated": "RESTART NOW", "no_git": "OPEN GITHUB PAGE",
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

    def exit(self):
        self.app.go(MainMenu(self.app))


# ---------------------------------------------------------------------- sections
class ControlsSection:
    """Every action and its key. Enter (or click) a line, then press the new key."""

    TITLES = {"left": "Move left", "right": "Move right", "jump": "Jump",
              "up": "Up / high guard", "down": "Duck", "sprint": "Sprint",
              "punch": "Punch", "kick": "Kick", "block": "Block",
              "push": "Push", "grab": "Grab (hold)"}

    def __init__(self, app):
        self.app = app
        self.waiting = None  # (player, action) waiting for a new key

    def items(self):
        items = []
        for player in range(C.LOCAL_PLAYERS):
            prefix = f"P{player + 1} " if C.LOCAL_PLAYERS > 1 else ""
            for action in settings.ACTIONS:
                items.append(Item(self.label_for(player, action, prefix),
                                  lambda p=player, a=action: self.wait_for(p, a)))
        items.append(Item("Restore default keys", self.restore))
        return items

    def label_for(self, player, action, prefix):
        def label():
            if self.waiting == (player, action):
                return f"{prefix}{self.TITLES[action]}:  press a key"
            key = self.app.options["keys"][player][action].upper()
            return f"{prefix}{self.TITLES[action]}:  {key}"
        return label

    def hint(self):
        if self.waiting:
            return "Press the new key, or Esc to cancel."
        return "Up+Punch uppercut. In the air Duck+Punch/Kick dive bombs. Hold Grab, mash Push."

    def wait_for(self, player, action):
        self.waiting = (player, action)

    def capture(self, event):
        if not self.waiting:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key != pygame.K_ESCAPE:
                self.bind(event.key)
            self.waiting = None
        return True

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


class ColorSection:
    """Your fighter's colour: run through the ready-made colours, set red,
    green and blue, or type a hex code. The fighter on the left of the main
    menu shows it straight away."""

    def __init__(self, app):
        self.app = app
        self.typing = None  # (what, text) while typing a number or hex code
        app.options.setdefault("fighter_color", "")

    def items(self):
        def channel(name, index):
            return Item(lambda: f"{name}:  < {self.rgb[index]} >", lambda: self.start_typing(index),
                        adjust=lambda step: self.nudge(index, step * 5))
        return [
            Item(lambda: f"Colour:  < {self.preset_name()} >", lambda: self.next_preset(1),
                 adjust=self.next_preset),
            channel("Red", 0), channel("Green", 1), channel("Blue", 2),
            Item(lambda: f"Hex:  {colors.to_hex(self.rgb)}", lambda: self.start_typing("hex")),
            Item("Use the usual colour", self.reset),
        ]

    @property
    def rgb(self):
        return colors.parse(self.app.options["fighter_color"]) or sprites.COLORS[0]

    def preset_name(self):
        for name, rgb in colors.PRESETS:
            if rgb == tuple(self.rgb):
                return name
        return "CUSTOM"

    def next_preset(self, step):
        choices = [rgb for _, rgb in colors.PRESETS]
        current = tuple(self.rgb)
        index = choices.index(current) if current in choices else -1 if step > 0 else 0
        self.set(choices[(index + step) % len(choices)])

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

    def hint(self):
        if self.typing:
            what, typed = self.typing
            label = "Hex code" if what == "hex" else ("Red", "Green", "Blue")[what]
            return f"{label}: {typed}_    (Enter to set, Esc to cancel)"
        return "Left/Right to change, Enter on a line to type. Everyone sees it in LAN games."

    def capture(self, event):
        if not self.typing:
            return False
        if event.type != pygame.KEYDOWN:
            return True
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
        return True


class SettingsScreen(HomePage):
    """Settings, on the main menu screen. The categories drop their settings
    down below them; with a category given, that category on its own page."""

    CATEGORIES = ("DISPLAY", "AUDIO", "MATCH RULES")
    HINTS = {"DISPLAY": "F11 also switches full screen.",
             "AUDIO": "The music buttons and their keys are at the top left.",
             "MATCH RULES": "Changes apply from the next match."}

    def __init__(self, app, show=None, leave=None, category=None):
        self.app = app
        self.show = show or app.go
        self.category = category
        self.picker = FilePicker(app)
        self.controls = ControlsSection(app)
        self.colour = ColorSection(app)
        if category is None:
            items = [expander(name, lambda name=name: self.section_items(name))
                     for name in self.CATEGORIES]
            items.append(expander("CONTROLS", self.controls.items))
            items.append(expander("FIGHTER COLOUR", self.colour.items))
            caption, depth = "MAIN MENU  >  SETTINGS", 1
        else:
            items = self.section_items(category)
            caption, depth = f"MAIN MENU  >  SETTINGS  >  {category}", 2
        if leave:
            caption = caption.replace("MAIN MENU  >  ", "")
        super().__init__(app, caption, items, depth, self.hint_line, leave)

    def section_items(self, category):
        app, o = self.app, self.app.options

        def flag(label, key, on="ON", off="OFF"):
            return Item(lambda: f"{label}:  {on if o[key] else off}",
                        adjust=lambda _: self.set(key, not o[key]))

        def level(label, key):
            return Item(lambda: f"{label}:  < {o[key] * 10}% >",
                        adjust=lambda d: self.set(key, max(0, min(10, o[key] + d))))

        def cycle(label, key, values, names):
            return Item(lambda: f"{label}:  < {names[values.index(o[key])]} >",
                        adjust=lambda d: self.set(key, values[(values.index(o[key]) + d) % len(values)]))

        return {
            "DISPLAY": lambda: [flag("Full screen", "fullscreen")],
            "AUDIO": lambda: [
                flag("Music", "music_on"),
                Item(lambda: f"Mute:  {'YES' if app.audio.muted else 'NO'}",
                     self.toggle_mute, adjust=lambda _: self.toggle_mute()),
                level("Music volume", "music_volume"),
                level("Gameplay volume", "sfx_volume"),
                flag("Shuffle music", "shuffle"),
                Item(self.opening_label, lambda: self.change_opening(1), adjust=self.change_opening),
                Item("Add music files...", self.pick_files),
            ],
            "MATCH RULES": lambda: [
                cycle("Rounds to win", "rounds_to_win", (1, 2, 3), ("1", "2", "3")),
                cycle("Round time", "round_seconds", (0, 60, 99), ("NO LIMIT", "60s", "99s")),
            ],
        }[category]()

    def section(self):
        """Which part is showing: a category name, or None for the list."""
        if self.category:
            return self.category
        return self.open_name if self.open is not None else None

    def hint_line(self):
        if self.picker.busy:
            return "Choose your music in the file window..."
        part = self.section()
        if part == "CONTROLS":
            return self.controls.hint()
        if part == "FIGHTER COLOUR":
            return self.colour.hint()
        if part is None:
            return "Pick a category. Esc goes back."
        return self.HINTS[part]

    def set(self, key, value):
        self.app.options[key] = value
        settings.save(self.app.options)
        if key == "fullscreen":
            self.app.open_window()
        else:
            self.app.audio.apply()

    def toggle_mute(self):
        self.app.audio.toggle_mute()

    def opening_choices(self):
        sound = self.app.audio
        sound.rescan()
        choices = [""] + list(sound.tracks)
        current = self.app.options["opening_track"]
        if current and current not in choices:
            choices.append(current)  # chosen before, but the file has gone
        return choices

    def opening_label(self):
        current = self.app.options["opening_track"]
        if not current:
            name = "NONE"
        else:
            name = os.path.splitext(current)[0][:22]
            if current not in self.app.audio.tracks:
                name += " (missing)"
        return f"Opening song:  < {name} >"

    def change_opening(self, step):
        choices = self.opening_choices()
        current = self.app.options["opening_track"]
        index = choices.index(current) if current in choices else 0
        self.app.options["opening_track"] = choices[(index + step) % len(choices)]
        settings.save(self.app.options)

    def pick_files(self):
        self.picker.open("Choose music", self.app.add_music, many=True)

    def update(self):
        super().update()
        self.picker.update()

    def capture(self, event):
        if self.picker.busy:
            return True  # wait for the file window
        part = self.section()
        if part == "CONTROLS":
            return self.controls.capture(event)
        if part == "FIGHTER COLOUR":
            return self.colour.capture(event)
        return False

    def exit(self):
        if self.category:
            self.show(SettingsScreen(self.app, self.show, self.leave))
        elif self.leave:
            self.leave()
        else:
            self.app.go(MainMenu(self.app))

    def draw_extra(self, surface):
        if self.leave and self.section() == "FIGHTER COLOUR":  # no menu fighter over a fight
            pygame.draw.rect(surface, (30, 16, 32), (C.WIDTH // 2 - 40, 300, 80, 26), border_radius=4)
            pygame.draw.rect(surface, self.colour.rgb, (C.WIDTH // 2 - 37, 303, 74, 20),
                             border_radius=3)

    def close(self):
        self.picker.close()


class ControlsScreen(HomePage):
    """The controls on a page of their own (the settings show them as a drop-down)."""

    def __init__(self, app, show=None, leave=None):
        self.show = show or app.go
        self.section = ControlsSection(app)
        caption = "SETTINGS  >  CONTROLS" if leave else "MAIN MENU  >  SETTINGS  >  CONTROLS"
        super().__init__(app, caption, self.section.items(), depth=2, hint=self.section.hint,
                         leave=leave)

    @property
    def waiting(self):
        return self.section.waiting

    @waiting.setter
    def waiting(self, value):
        self.section.waiting = value

    def bind(self, key):
        self.section.bind(key)

    def restore(self):
        self.section.restore()

    def capture(self, event):
        return self.section.capture(event)

    def exit(self):
        self.show(SettingsScreen(self.app, self.show, self.leave))


class ColorScreen(HomePage):
    """The fighter colour on a page of its own (the settings show it as a drop-down)."""

    def __init__(self, app, show=None, leave=None):
        self.show = show or app.go
        self.section = ColorSection(app)
        caption = "SETTINGS  >  FIGHTER COLOUR" if leave else \
            "MAIN MENU  >  SETTINGS  >  FIGHTER COLOUR"
        super().__init__(app, caption, self.section.items(), depth=2, hint=self.section.hint,
                         leave=leave)

    @property
    def typing(self):
        return self.section.typing

    @property
    def rgb(self):
        return self.section.rgb

    def capture(self, event):
        return self.section.capture(event)

    def exit(self):
        self.show(SettingsScreen(self.app, self.show, self.leave))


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
