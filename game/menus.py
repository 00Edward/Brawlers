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
                 pygame.K_F9, pygame.K_F10, pygame.K_F11, pygame.K_EQUALS, pygame.K_MINUS,
                 pygame.K_KP_PLUS, pygame.K_KP_MINUS)  # + and - add and remove Dojo CPUs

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
    elif kind == "shuffle":  # two crossing arrows
        pygame.draw.line(surface, color, (x, y - 3), (x + 9, y + 3), 2)
        pygame.draw.line(surface, color, (x, y + 3), (x + 9, y - 3), 2)
        for tip_y in (y - 3, y + 3):
            pygame.draw.polygon(surface, color, ((x + 12, tip_y), (x + 8, tip_y - 3), (x + 8, tip_y + 3)))
    elif kind.startswith("repeat"):  # a loop; "1" inside for one song; dim when off
        shade = color if kind != "repeat_off" else (110, 96, 120)
        pygame.draw.rect(surface, shade, (x, y - 4, 12, 8), 2, border_radius=3)
        pygame.draw.polygon(surface, shade, ((x + 9, y - 7), (x + 12, y - 4), (x + 9, y - 1)))
        if kind == "repeat_one":
            pygame.draw.line(surface, shade, (x + 6, y - 2), (x + 6, y + 2), 2)
    else:  # two triangles and a bar, mirrored for previous
        def at(px):
            return x + (px if kind == "next" else 11 - px)
        for left in (0, 5):
            pygame.draw.polygon(surface, color, ((at(left), y - 4), (at(left), y + 4),
                                                 (at(left + 4), y)))
        pygame.draw.line(surface, color, (at(10), y - 4), (at(10), y + 4), 2)


MUSIC_BUTTONS = (("mute", "F6"), ("previous", "F7"), ("next", "F8"), ("shuffle", "F9"),
                 ("repeat", "F10"))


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
        if action == "repeat":
            kind = "repeat_" + app.options.get("repeat", "all")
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
        self.disabled = False   # shown darkened, and cannot be chosen
        self.columns = None     # (left text, right text) functions: drawn as two columns

    def text(self):
        return self.label() if callable(self.label) else self.label


class ItemList:
    """A vertical menu driven by keyboard or mouse. With wheel=True and more
    choices than fit, it becomes a waterfall: the chosen line sits at the top at
    full size, the lines below it get smaller the further down they are, and
    the lines above simply go out of sight as you move down the list."""

    WHEEL_AFTER = 6  # more choices than this make a waterfall
    FIT = 160        # height a squeezed list may take
    DROP_FRAMES = 10  # how long rows take to drop into place
    DEPTH = 180      # how far down the screen the waterfall runs

    def __init__(self, app, items, top, spacing=30, size=28, width=380, center=C.WIDTH // 2,
                 wheel=False):
        self.app, self.items = app, items
        self.top, self.spacing, self.size = top, spacing, size
        self.width = width
        self.center = center
        self.index = 0
        self.wheel = wheel
        self.scroll = 0.0  # where the wheel is turned to (eases toward index)
        self.drop = None   # (start frame, old centre of each line, where new lines come from)

    @property
    def spinning(self):
        # A drop-down keeps the whole list in view (squeezed), so it never spins.
        return self.wheel and len(self.items) > self.WHEEL_AFTER and \
            not any(item.disabled for item in self.items)

    @property
    def step(self):
        """Line spacing: squeezed to fit when a drop-down makes the list long."""
        if self.wheel and len(self.items) > self.WHEEL_AFTER:
            return min(self.spacing, self.FIT / (len(self.items) - 1))
        return self.spacing

    @property
    def text_size(self):
        return min(self.size, round(self.size * self.step / self.spacing) + 4)

    @property
    def middle(self):
        """Where the chosen line sits: the top of the list."""
        return self.top

    def place(self, i):
        """(centre y, scale, opacity) of line i on the waterfall."""
        offset = i - self.scroll
        if offset < 0:  # above the chosen line: slides up and out of sight
            return self.top + offset * self.spacing, 1.0, 255
        scale = max(0.66, 1 - 0.07 * offset)  # smaller further down, still readable
        # Each line is a little shorter than the one above, down to half height.
        if offset <= 5:
            drop = offset - 0.05 * offset * offset
        else:
            drop = 3.75 + 0.5 * (offset - 5)
        return self.top + self.spacing * drop, scale, 255

    def rect(self, i):
        if self.spinning:
            y, scale, _ = self.place(i)
            height = max(8, round(self.spacing * scale))
            return pygame.Rect(self.center - self.width // 2, round(y - height / 2),
                               self.width, height)
        step = self.step
        y = self.top + i * step
        if self.drop:  # rows sliding to their new places, like a cash register
            start, old, origin = self.drop
            frames = self.app.frame_count - start
            item = self.items[i]
            if id(item) in old:
                t = frames / self.DROP_FRAMES
                from_y = old[id(item)]
            else:  # a new bubble drops out from under the line it belongs to
                order = sum(1 for other in self.items[:i] if id(other) not in old)
                t = (frames - 2 * order) / self.DROP_FRAMES
                from_y = origin if origin is not None else y
            t = max(0.0, min(1.0, t))
            settle = 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2  # a small bounce as it lands
            y = from_y + (y - from_y) * settle
            if frames > self.DROP_FRAMES + 2 * len(self.items):
                self.drop = None
        return pygame.Rect(self.center - self.width // 2, round(y - step / 2),
                           self.width, max(8, round(step)))

    def draw_columns(self, surface, item, y, size, selected, left=None, right=None):
        """An action on the left and its key on the right, in a key cap, so the
        lines line up in two columns."""
        left = self.center - self.width // 2 + 14 if left is None else left
        right = self.center + self.width // 2 - 14 if right is None else right
        size = max(10, round(size * 0.78))
        name, key = item.columns[0](), item.columns[1]()
        text.draw(surface, name, (left, y), size, GOLD if selected else CREAM, anchor="midleft")
        cap = text.render(key, size, CREAM).get_rect()
        cap.inflate_ip(12, 2)
        cap.midright = (right, y)
        pygame.draw.rect(surface, (30, 16, 32), cap, border_radius=4)
        pygame.draw.rect(surface, GOLD if selected else (110, 92, 120), cap, 1, border_radius=4)
        text.draw(surface, key, cap.center, size, GOLD if selected else CREAM)

    def positions(self):
        """Where each line's centre is now."""
        return {id(item): self.rect(i).centery for i, item in enumerate(self.items)}

    def start_drop(self, old, origin):
        if not self.spinning:
            self.drop = (self.app.frame_count, old, origin)

    def visible(self, i):
        if not self.spinning:
            return True
        offset = i - self.scroll
        return offset > -0.45 and self.place(i)[0] < self.top + self.DEPTH

    def move(self, step):
        for _ in range(len(self.items)):  # skip lines that cannot be chosen
            self.index = (self.index + step) % len(self.items)
            if not self.items[self.index].disabled:
                break
        self.app.audio.sfx("menu")

    def activate(self, direction=0):
        item = self.items[self.index]
        if item.disabled:
            return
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
                if not self.visible(i) or not self.rect(i).collidepoint(pos) \
                        or self.items[i].disabled:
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
            size = self.text_size
            for i, item in enumerate(self.items):
                selected = i == self.index
                rect = self.rect(i)
                if item.child:  # a bubble dropped down from the choice above
                    pygame.draw.rect(surface, (120, 70, 120) if selected else (66, 46, 88),
                                     rect.inflate(-24, -4), border_radius=rect.h // 2)
                elif selected:
                    pygame.draw.rect(surface, (120, 70, 120), rect.inflate(0, -4), border_radius=4)
                if item.disabled:  # a dark hue: out of reach until the drop-down closes
                    shade = pygame.Surface((rect.w - 40, max(4, rect.h - 4)), pygame.SRCALPHA)
                    pygame.draw.rect(shade, (14, 6, 20, 150), shade.get_rect(),
                                     border_radius=shade.get_height() // 2)
                    surface.blit(shade, shade.get_rect(center=rect.center))
                    text.draw(surface, item.text(), rect.center, size, (110, 92, 120))
                    continue
                if item.columns:
                    self.draw_columns(surface, item, rect.centery, size, selected)
                    continue
                text.draw(surface, item.text(), rect.center,
                          size - 3 if item.child else size, GOLD if selected else CREAM)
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
            line = pygame.Surface((self.width + 40, size + 8), pygame.SRCALPHA)
            if item.columns:
                self.draw_columns(line, item, line.get_height() // 2, size, i == self.index,
                                  left=20, right=line.get_width() - 20)
            else:
                text.draw(line, item.text(), (line.get_width() // 2, line.get_height() // 2), size,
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

    def __init__(self, box, facing, seed=0, spot=None):
        import random
        self.box, self.facing = box, facing
        # Where in the box it stands: by default near the side it faces away from.
        self.spot = spot if spot is not None else \
            (box.x + 46 if facing == 1 else box.right - 46)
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
        x = self.spot + self.drift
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
    user_box, cpu_box = pygame.Rect(40, 140, 130, 170), pygame.Rect(470, 140, 130, 170)
    cpus = app.options.get("cpus", 1)
    if len(getattr(app, "menu_fighters", None) or []) != 1 + cpus:
        spots = {0: [], 1: [(-1, None)],
                 2: [(-1, cpu_box.right - 36), (1, cpu_box.x + 36)],  # facing each other
                 3: [(-1, cpu_box.right - 30), (1, cpu_box.x + 30), (-1, cpu_box.centerx + 4)]}
        cpu_spots = [ShadowBoxer(cpu_box, facing, seed=2 + n, spot=spot)
                     for n, (facing, spot) in enumerate(spots[cpus])]
        app.menu_fighters = [ShadowBoxer(user_box, 1, seed=1)] + cpu_spots
    app.color_wheels = {}
    mouse = app.to_canvas(pygame.mouse.get_pos()) if pygame.mouse.get_focused() else (-1, -1)
    for box, label, corner, owner in ((user_box, "USER", (user_box.right - 14, user_box.top + 14), 0),
                                      (cpu_box, "CPU",
                                       (cpu_box.left + 14, cpu_box.top + 14), 1)):
        pygame.draw.rect(surface, (168, 108, 120), box, border_radius=8)
        # The label in the outer corner; the colour wheel in the inner one.
        if owner == 0:
            text.draw(surface, label, (box.x + 8, box.top + 6), 18, CREAM, anchor="topleft")
        else:
            text.draw(surface, label, (box.right - 8, box.top + 6), 18, CREAM, anchor="topright")
        button = pygame.Rect(0, 0, 24, 24)
        button.center = corner
        app.color_wheels[owner] = button
    for player, boxer in enumerate(app.menu_fighters):
        if boxer.drawn != app.frame_count:  # one step per frame, whichever page draws
            boxer.drawn = app.frame_count
            boxer.update()
        boxer.draw(surface, app.sprites, fighter_color(app, player))
    for owner, button in app.color_wheels.items():
        _color_wheel(surface, button.center, 8, button.collidepoint(mouse))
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
            Item("QUIT", app.quit_with_a_punch),
        ])
        self.frame = 0

    def update(self):
        self.frame += 1

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and self.CPU_BUTTON.collidepoint(self.app.to_canvas(event.pos)):
            count = cycle_cpus(self.app)
            self.app.audio.sfx("menu")
            self.app.toast(cpu_label(count))
            return
        self.items.handle(event)

    CPU_BUTTON = pygame.Rect(470, 315, 130, 22)

    def draw(self, surface):
        draw_home(surface, self.app, self.frame, self.items, "MAIN MENU", reel=self.reel)
        button = self.CPU_BUTTON
        hover = button.collidepoint(self.app.to_canvas(pygame.mouse.get_pos())) \
            if pygame.mouse.get_focused() else False
        pygame.draw.rect(surface, (120, 70, 120) if hover else (66, 46, 88), button,
                         border_radius=button.h // 2)
        text.draw(surface, cpu_label(self.app.options.get("cpus", 1)), button.center, 20,
                  GOLD if hover else CREAM)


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
            # BACK floats up to sit right under the bubbles, the only choices left;
            # closing throws it back down to the bottom.
            self.items.items = (self.base[:self.open + 1] + bubbles + [self.back_item]
                                + self.base[self.open + 1:])
        for item in self.base:  # only the bubbles (and BACK) can be chosen while open
            item.disabled = self.open is not None
        self.items.index = min(self.items.index, len(self.items.items) - 1)

    def toggle(self, i):
        if self.open == i:
            self.close_drop_down()
            return
        old = self.items.positions()
        self.open = i
        self.rebuild()
        self.items.index = i + 1  # the first bubble
        self.items.scroll = float(i + 1)
        self.items.start_drop(old, old.get(id(self.base[i])))
        self.app.audio.sfx("register")

    def close_drop_down(self):
        index = self.open
        old = self.items.positions()
        self.open = None
        self.rebuild()
        self.items.index = index
        self.items.scroll = float(index)
        self.items.start_drop(old, old.get(id(self.base[index])))  # the drawer shuts
        self.app.audio.sfx("register_close")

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
                item = Item(self.label_for(player, action, prefix),
                            lambda p=player, a=action: self.wait_for(p, a))
                # Two columns: what it does on the left, its key on the right.
                item.columns = (lambda p=prefix, a=action: p + self.TITLES[a],
                                lambda p=player, a=action: self.key_for(p, a))
                items.append(item)
        items.append(Item("Restore default keys", self.restore))
        return items

    def key_for(self, player, action):
        if self.waiting == (player, action):
            return "PRESS A KEY"
        return self.app.options["keys"][player][action].upper()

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
    DROP_DOWN_MAX = 4  # up to this many settings drop down; more get their own page
    HINTS = {"DISPLAY": "F11 also switches full screen.",
             "AUDIO": "The music buttons and their keys are at the top left.",
             "MATCH RULES": "Changes apply from the next match."}

    def __init__(self, app, show=None, leave=None, category=None):
        self.app = app
        self.show = show or app.go
        self.category = category
        self.uninstall_armed = False
        self.picker = FilePicker(app)
        self.controls = ControlsSection(app)
        self.colour = ColorSection(app)
        if category is None:
            # A short category drops its settings down in place; a long one
            # keeps a page of its own.
            items = []
            for name in self.CATEGORIES:
                if len(self.section_items(name)) <= self.DROP_DOWN_MAX:
                    items.append(expander(name, lambda name=name: self.section_items(name)))
                else:
                    items.append(Item(f"{name}  >", lambda name=name: self.show(
                        SettingsScreen(app, self.show, leave, name))))
            items.append(Item("CONTROLS  >", lambda: self.show(ControlsScreen(app, self.show, leave))))
            items.append(expander("FIGHTERS", self.fighter_items))
            if not leave:  # from the main menu only, never in the middle of a fight
                items.append(Item(lambda: "PRESS AGAIN TO UNINSTALL" if self.uninstall_armed
                                  else "UNINSTALL", self.uninstall))
            caption, depth = "MAIN MENU  >  SETTINGS", 1
        else:
            items = self.section_items(category)
            caption, depth = f"MAIN MENU  >  SETTINGS  >  {category}", 2
        if leave:
            caption = caption.replace("MAIN MENU  >  ", "")
        super().__init__(app, caption, items, depth, self.hint_line, leave)
        if category is None and not leave:
            self.items.WHEEL_AFTER = len(items) + 1  # the categories stay a plain list

    def fighter_items(self):
        """USER and CPU colours, and how many CPUs."""
        app, leave = self.app, self.leave

        def colour(player):
            return lambda: self.show(ColorPage(
                app, player, back=lambda: self.show(SettingsScreen(app, self.show, leave))))
        items = [Item(lambda: f"CPUs:  < {app.options.get('cpus', 1)} >",
                      lambda: cycle_cpus(app),
                      adjust=lambda d: set_cpus(app, app.options.get("cpus", 1) + d)),
                 Item("USER COLOUR  >", colour(0))]
        for cpu in range(1, app.options.get("cpus", 1) + 1):
            items.append(Item(f"CPU {cpu} COLOUR  >", colour(cpu)))
        return items

    def uninstall(self):
        """Two presses: then the uninstall window opens and the game closes."""
        if not self.uninstall_armed:
            self.uninstall_armed = True
            self.app.toast("Press UNINSTALL again to remove Mono Brawl")
            return
        self.uninstall_armed = False
        try:
            started = version.start_uninstall()
        except OSError:
            started = False
        if started:
            self.app.quit()
        else:
            self.app.toast("Uninstall is not available for this copy of the game")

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
        if part == "FIGHTERS":
            return "The USER is on the left of the menu; the CPUs are on the right."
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


COLOR_KEYS = ("fighter_color", "fighter_color_2", "fighter_color_3", "fighter_color_4")
FIGHTER_NAMES = ("USER", "CPU 1", "CPU 2", "CPU 3")
MAX_CPUS = 3


def fighter_color(app, player):
    """The colour chosen for the user (0), CPU 1 or CPU 2, or the usual one."""
    return colors.parse(app.options.get(COLOR_KEYS[player], "")) or sprites.COLORS[player]


def set_cpus(app, count):
    app.options["cpus"] = max(0, min(MAX_CPUS, count))
    settings.save(app.options)


def cpu_label(count):
    """How many CPUs, as the main menu's CPU button shows it: 0 CPUS, 1 CPU, 2 CPUS."""
    return f"{count} CPU" if count == 1 else f"{count} CPUS"


def cycle_cpus(app):
    """The CPUS button: one more each press, then back to none after the limit."""
    set_cpus(app, (app.options.get("cpus", 1) + 1) % (MAX_CPUS + 1))
    return app.options["cpus"]


def _color_wheel(surface, center, radius, hover):
    """The small colour-wheel button in a fighter box's inner top corner."""
    import math
    pygame.draw.circle(surface, (30, 16, 32), center, radius + 3)
    for step in range(24):
        a1, a2 = math.tau * step / 24, math.tau * (step + 1) / 24
        hue = pygame.Color(0)
        hue.hsva = (step * 15, 90, 100, 100)
        pygame.draw.polygon(surface, hue, (center,
                                           (center[0] + math.cos(a1) * radius, center[1] + math.sin(a1) * radius),
                                           (center[0] + math.cos(a2) * radius, center[1] + math.sin(a2) * radius)))
    pygame.draw.circle(surface, (250, 250, 250), center, radius // 3)
    pygame.draw.circle(surface, GOLD if hover else (30, 16, 32), center, radius + 2, 2)


class StageSelect(Scene):
    """DOJO: choose a stage from its picture."""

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


class ColorPage(Scene):
    """A fighter's colour: pick it on the colour square and hue strip, or type
    it into the HEX bubble (#FF8800) or the RGB bubble (255,136,0)."""

    SQUARE = pygame.Rect(286, 74, 150, 150)  # saturation across, brightness down
    STRIP = pygame.Rect(448, 74, 20, 150)    # hue
    HEX = pygame.Rect(286, 234, 304, 24)     # type a hex code
    RGB = pygame.Rect(286, 263, 304, 24)     # type red, green and blue
    RESET = pygame.Rect(286, 298, 148, 26)
    BACK = pygame.Rect(442, 298, 148, 26)

    TAB_Y = 58

    def __init__(self, app, player=0, back=None):
        super().__init__(app)
        self.choose(player)
        self.go_back = back or (lambda: app.go(MainMenu(app)))
        self.frame = 0
        self.dragging = None
        self.typing = None  # "hex" or "rgb" while typing into that bubble
        self.entry = ""     # the hex digits typed so far
        self.fields = ["", "", ""]  # red, green and blue typed so far
        self.field = 0      # which of them is being typed
        self.square_hue = None
        self.square = None

    def choose(self, player):
        """Edit the USER (0), CPU 1 or CPU 2."""
        self.player = player
        self.key = COLOR_KEYS[player]
        self.hsv = self.hsv_of(fighter_color(self.app, player))

    def tabs(self):
        """[(player, label, rect)]: a tab for the USER and each CPU."""
        count = 1 + max(1, self.app.options.get("cpus", 1))
        return [(player, FIGHTER_NAMES[player], pygame.Rect(286 + player * 76, self.TAB_Y - 9, 70, 18))
                for player in range(count)]

    @staticmethod
    def hsv_of(rgb):
        color = pygame.Color(*rgb)
        h, s, v, _ = color.hsva
        return [h, s, v]

    @property
    def rgb(self):
        return fighter_color(self.app, self.player)

    def set_rgb(self, rgb, save=True):
        self.app.options[self.key] = colors.to_hex(tuple(max(0, min(255, int(c))) for c in rgb))
        if save:
            settings.save(self.app.options)

    def set_hsv(self, save=False):
        color = pygame.Color(0)
        color.hsva = (self.hsv[0] % 360, self.hsv[1], self.hsv[2], 100)
        self.set_rgb((color.r, color.g, color.b), save)

    def start_typing(self, what):
        self.typing = what
        self.entry, self.fields, self.field = "", ["", "", ""], 0

    def finish_typing(self):
        if self.typing == "hex":
            rgb = colors.parse(self.entry) if len(self.entry) == 6 else None
            problem = "Type all six hex digits, like D23C30"
        else:
            numbers = [int(f) for f in self.fields if f]
            rgb = tuple(numbers) if len(numbers) == 3 and max(numbers) <= 255 else None
            problem = "Type three numbers from 0 to 255"
        if rgb:
            self.set_rgb(rgb)
            self.hsv = self.hsv_of(rgb)
            self.typing = None
        else:
            self.app.toast(problem)

    def type_key(self, event):
        """A key pressed while typing into the HEX or RGB bubble."""
        key, char = event.key, event.unicode or ""
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.finish_typing()
        elif key == pygame.K_ESCAPE:
            self.typing = None
        elif self.typing == "hex":
            if key == pygame.K_BACKSPACE:
                self.entry = self.entry[:-1]
            elif char and char in "0123456789abcdefABCDEF" and len(self.entry) < 6:
                self.entry += char.upper()
        else:
            if key == pygame.K_BACKSPACE:
                if not self.fields[self.field] and self.field > 0:
                    self.field -= 1
                self.fields[self.field] = self.fields[self.field][:-1]
            elif key == pygame.K_LEFT:
                self.field = max(0, self.field - 1)
            elif key in (pygame.K_RIGHT, pygame.K_TAB) or char in (",", " "):
                self.field = min(2, self.field + 1)
            elif char.isdigit() and len(self.fields[self.field]) < 3:
                self.fields[self.field] += char
                if len(self.fields[self.field]) == 3:  # full: on to the next one
                    self.field = min(2, self.field + 1)

    def bubble_text(self, which):
        """What a bubble says: the colour, or what is being typed, with gaps."""
        if which == "hex":
            if self.typing == "hex":
                return "#" + self.entry + "_" * (6 - len(self.entry))
            return colors.to_hex(self.rgb)
        if self.typing == "rgb":
            parts = [f + "_" * (3 - len(f)) for f in self.fields]
            return "(" + ", ".join(parts) + ")"
        return "({}, {}, {})".format(*self.rgb)

    def pick(self, pos):
        x, y = pos
        if self.dragging == "square":
            box = self.SQUARE
            self.hsv[1] = max(0.0, min(100.0, (x - box.left) / (box.w - 1) * 100))
            self.hsv[2] = max(0.0, min(100.0, 100 - (y - box.top) / (box.h - 1) * 100))
        elif self.dragging == "strip":
            box = self.STRIP
            self.hsv[0] = max(0.0, min(359.0, (y - box.top) / (box.h - 1) * 359))
        self.set_hsv()

    def reset(self):
        self.app.options[self.key] = ""
        settings.save(self.app.options)
        self.hsv = self.hsv_of(self.rgb)

    def handle(self, event):
        if self.typing is not None:
            if event.type == pygame.KEYDOWN:
                self.type_key(event)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = self.app.to_canvas(event.pos)
                if self.HEX.collidepoint(pos) and self.typing != "hex":
                    self.start_typing("hex")
                elif self.RGB.collidepoint(pos) and self.typing != "rgb":
                    self.start_typing("rgb")
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.go_back()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.start_typing("hex")
            elif event.key == pygame.K_TAB:
                self.start_typing("rgb")
            elif event.key in (pygame.K_UP, pygame.K_DOWN):  # the next fighter in the tree
                count = 1 + max(1, self.app.options.get("cpus", 1))
                self.choose((self.player + (1 if event.key == pygame.K_DOWN else -1)) % count)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):  # nudge the hue
                self.hsv[0] = (self.hsv[0] + (-6 if event.key == pygame.K_LEFT else 6)) % 360
                self.set_hsv(save=True)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.app.to_canvas(event.pos)
            for player, label, rect in self.tabs():
                if rect.collidepoint(pos):
                    if player == "cpus":  # one CPU or two
                        set_cpus(self.app, 3 - self.app.options.get("cpus", 1))
                        if self.player > self.app.options["cpus"]:
                            self.choose(1)
                    else:
                        self.choose(player)
                    self.app.audio.sfx("menu")
                    return
            if self.SQUARE.collidepoint(pos):
                self.dragging = "square"
                self.pick(pos)
            elif self.STRIP.collidepoint(pos):
                self.dragging = "strip"
                self.pick(pos)
            elif self.HEX.collidepoint(pos):
                self.start_typing("hex")
            elif self.RGB.collidepoint(pos):
                self.start_typing("rgb")
            elif self.RESET.collidepoint(pos):
                self.reset()
            elif self.BACK.collidepoint(pos):
                self.go_back()
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self.pick(self.app.to_canvas(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = None
            settings.save(self.app.options)

    def update(self):
        self.frame += 1

    def square_for(self, hue):
        """The saturation/brightness square for one hue (made when it changes)."""
        if self.square_hue != round(hue) or self.square is None:
            small = pygame.Surface((50, 50))
            color = pygame.Color(0)
            for y in range(50):
                for x in range(50):
                    color.hsva = (round(hue) % 360, x * 2, 100 - y * 2, 100)
                    small.set_at((x, y), color)
            self.square = pygame.transform.smoothscale(small, self.SQUARE.size)
            self.square_hue = round(hue)
        return self.square

    def draw(self, surface):
        backdrop(surface)
        for player, label, rect in self.tabs():
            chosen = player == self.player
            pygame.draw.rect(surface, (120, 70, 120) if chosen else (66, 46, 88), rect,
                             border_radius=rect.h // 2)
            text.draw(surface, label, rect.center, 16, GOLD if chosen else CREAM)
        # The fighter, large, on the box colour so any colour shows up.
        panel = pygame.Rect(40, 74, 220, 232)
        pygame.draw.rect(surface, (168, 108, 120), panel, border_radius=10)
        layer = pygame.Surface((180, 140), pygame.SRCALPHA)
        facing = 1 if self.player == 0 else -1
        self.app.sprites.draw(layer, self.player, "idle", facing, self.frame // 12 % 4, 90, 127,
                              color=self.rgb)
        surface.blit(pygame.transform.scale(layer, (252, 196)), (panel.x - 16, panel.y + 30))
        # The picker
        h, s, v = self.hsv
        surface.blit(self.square_for(h), self.SQUARE)
        pygame.draw.rect(surface, (30, 16, 32), self.SQUARE, 2)
        strip = self.STRIP
        for y in range(strip.h):
            hue = pygame.Color(0)
            hue.hsva = (y * 359 / (strip.h - 1), 100, 100, 100)
            surface.fill(hue, (strip.x, strip.y + y, strip.w, 1))
        pygame.draw.rect(surface, (30, 16, 32), strip, 2)
        mark = (round(self.SQUARE.left + s / 100 * (self.SQUARE.w - 1)),
                round(self.SQUARE.top + (100 - v) / 100 * (self.SQUARE.h - 1)))
        pygame.draw.circle(surface, (255, 255, 255), mark, 5, 2)
        pygame.draw.circle(surface, (0, 0, 0), mark, 7, 1)
        level = round(strip.top + h / 359 * (strip.h - 1))
        pygame.draw.rect(surface, (255, 255, 255), (strip.x - 3, level - 2, strip.w + 6, 5), 2)
        # The swatch, then one line for hex or red, green, blue.
        pygame.draw.rect(surface, (30, 16, 32), (480, 74, 110, 150), border_radius=6)
        pygame.draw.rect(surface, self.rgb, (486, 80, 98, 98), border_radius=4)
        text.draw(surface, colors.to_hex(self.rgb), (535, 194), 20)
        text.draw(surface, "{},{},{}".format(*self.rgb), (535, 212), 16, DIM)
        for which, rect in (("hex", self.HEX), ("rgb", self.RGB)):
            typing = self.typing == which
            pygame.draw.rect(surface, (30, 16, 32), rect, border_radius=rect.h // 2)
            if typing:
                pygame.draw.rect(surface, GOLD, rect, 2, border_radius=rect.h // 2)
            text.draw(surface, which.upper(), (rect.x + 14, rect.centery), 20, DIM, anchor="midleft")
            text.draw(surface, self.bubble_text(which), (rect.x + 62, rect.centery), 20,
                      GOLD if typing else CREAM, anchor="midleft")
            if not typing and self.typing is None:
                text.draw(surface, "click to type", (rect.right - 14, rect.centery), 16, DIM,
                          anchor="midright")
        for rect, label in ((self.RESET, "USUAL COLOUR"), (self.BACK, "BACK")):
            pygame.draw.rect(surface, (66, 46, 88), rect, border_radius=6)
            text.draw(surface, label, rect.center, 20)
        if self.typing == "rgb":
            hint = "Type red, green and blue (0-255); comma or Tab moves on. Enter sets it, Esc cancels."
        elif self.typing == "hex":
            hint = "Type six hex digits, then Enter. Esc cancels."
        else:
            hint = "Pick USER or a CPU at the top. Drag on the square and strip. Esc goes back."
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
