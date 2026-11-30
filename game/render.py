"""Draws stages, fighters, hit effects and the on-screen bars."""

import math
import random

import pygame

from . import backdrops, config as C
from . import sprites, text
from .levels import LEVELS

# Heavy hits: lightning lights the screen. One value per frame (opacity 0-255):
# a strike, a short dip, a second strike, then a fade.
LIGHTNING = (175, 195, 70, 25, 150, 135, 105, 80, 58, 40, 26, 15, 7)
LIGHTNING_COLOR = (188, 208, 255)
GRAVITY_LIGHTNING = (196, 128, 255)
BLUES = ((96, 214, 255), (60, 150, 255), (170, 236, 255), (255, 255, 255))
POPUP_FRAMES = 75
CALLOUT_TEXT = {"gravity_punch": "GRAVITY PUNCH!", "gravity_kick": "GRAVITY KICK!"}
# ...and a slow, deep rumble that dies away.
QUAKE_FRAMES = 32
QUAKE_PIXELS = 6


def _gradient(surface, top, bottom, height):
    band = 6
    for y in range(0, height, band):
        t = y / height
        color = [round(a + (b - a) * t) for a, b in zip(top, bottom)]
        surface.fill(color, (0, y, C.WIDTH, band))


# Background colours stay in the middle of the brightness range so that both the
# black and the white fighter stand out.
def _rooftops(surface):
    rng = random.Random(7)
    _gradient(surface, (88, 66, 128), (226, 132, 96), C.GROUND_Y)
    pygame.draw.circle(surface, (244, 188, 112), (486, 136), 44)
    for shade, base, low, high in (((134, 84, 128), 324, 70, 170), ((100, 70, 112), 324, 40, 110)):
        x = -10
        while x < C.WIDTH:
            width, height = rng.randrange(36, 80), rng.randrange(low, high)
            surface.fill(shade, (x, base - height, width - 3, height))
            for wy in range(base - height + 8, base - 10, 12):
                for wx in range(x + 6, x + width - 12, 11):
                    if rng.random() < 0.25:
                        surface.fill((214, 158, 108), (wx, wy, 4, 5))
            x += width
    surface.fill((122, 96, 100), (0, C.GROUND_Y, C.WIDTH, C.HEIGHT - C.GROUND_Y))
    surface.fill((186, 150, 132), (0, C.GROUND_Y, C.WIDTH, 4))
    for x in range(0, C.WIDTH, 40):
        surface.fill((98, 76, 86), (x, C.GROUND_Y + 4, 2, C.HEIGHT))


def _courtyard(surface):
    rng = random.Random(21)
    _gradient(surface, (78, 132, 156), (164, 192, 168), C.GROUND_Y)
    pygame.draw.polygon(surface, (98, 132, 140), ((0, 240), (130, 110), (250, 240)))
    pygame.draw.polygon(surface, (90, 122, 134), ((190, 240), (390, 84), (600, 240)))
    pygame.draw.polygon(surface, (194, 204, 196), ((353, 113), (390, 84), (432, 115), (392, 105)))
    for _ in range(46):
        x, y = rng.randrange(C.WIDTH), rng.randrange(212, 252)
        pygame.draw.circle(surface, (84, 126, 96), (x, y), rng.randrange(10, 24))
    surface.fill((172, 136, 106), (0, 246, C.WIDTH, C.GROUND_Y - 246))
    surface.fill((132, 72, 68), (0, 236, C.WIDTH, 12))
    for x in range(20, C.WIDTH, 100):
        surface.fill((146, 112, 92), (x, 248, 10, C.GROUND_Y - 248))
    surface.fill((134, 126, 112), (0, C.GROUND_Y, C.WIDTH, C.HEIGHT - C.GROUND_Y))
    surface.fill((190, 182, 158), (0, C.GROUND_Y, C.WIDTH, 4))
    for row, y in enumerate(range(C.GROUND_Y + 4, C.HEIGHT, 12)):
        surface.fill((108, 102, 94), (0, y + 11, C.WIDTH, 1))
        for x in range(row % 2 * 24, C.WIDTH, 48):
            surface.fill((108, 102, 94), (x, y, 1, 12))


SEA = (66, 118, 146)
SEA_LIGHT = (130, 176, 190)


def _island(surface):
    rng = random.Random(4)
    _gradient(surface, (96, 150, 176), (232, 176, 128), C.WATER_Y)
    pygame.draw.circle(surface, (250, 214, 140), (512, 120), 38)
    _far_sea(surface)
    _sea(surface)
    _island_body(surface, (204, 178, 128), (238, 214, 160), (126, 104, 92))
    # A palm on the island
    pygame.draw.line(surface, (104, 80, 64), (468, C.GROUND_Y), (490, 236), 6)
    for dx, dy in ((-34, 10), (-24, -10), (30, -8), (36, 12), (4, -18)):
        pygame.draw.line(surface, (74, 128, 88), (490, 236), (490 + dx, 236 + dy), 5)
    for _ in range(14):
        x = rng.randrange(140, 500)
        surface.fill((222, 196, 146), (x, C.GROUND_Y + 6 + rng.randrange(6), 3, 2))


def _far_sea(surface, alpha=255):
    """The sea out to the horizon, with distant islands sitting on it."""
    layer = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
    layer.fill((112, 158, 176), (0, 288, C.WIDTH, C.WATER_Y - 288))
    for y in range(292, C.WATER_Y, 6):
        for x in range((y * 5) % 40, C.WIDTH, 40):
            layer.fill((150, 190, 200), (x, y, 10, 1))
    for x, width, height in ((-30, 150, 26), (430, 120, 18), (560, 110, 30)):
        pygame.draw.ellipse(layer, (88, 116, 120), (x, 288 - height // 2, width, height))
    layer.fill((112, 158, 176), (0, 288, C.WIDTH, 1))
    layer.set_alpha(alpha)
    surface.blit(layer, (0, 0))


def _sea(surface):
    surface.fill(SEA, (0, C.WATER_Y, C.WIDTH, C.HEIGHT - C.WATER_Y))
    for y in range(C.WATER_Y + 4, C.HEIGHT, 7):
        for x in range((y * 7) % 30, C.WIDTH, 30):
            surface.fill(SEA_LIGHT, (x, y, 12, 1))
    surface.fill(SEA_LIGHT, (0, C.WATER_Y, C.WIDTH, 2))


def _island_body(surface, floor, edge, rock):
    left, right = LEVELS[2]["ground"]
    pygame.draw.polygon(surface, rock, ((left, C.GROUND_Y), (right, C.GROUND_Y),
                                       (right - 14, C.HEIGHT), (left + 14, C.HEIGHT)))
    surface.fill(floor, (left, C.GROUND_Y, right - left, 12))
    surface.fill(edge, (left, C.GROUND_Y, right - left, 4))
    for i in range(6):  # foam where the rock meets the sea
        surface.fill((236, 240, 236), (left + 4 - i * 3, C.WATER_Y + i, 8, 1))
        surface.fill((236, 240, 236), (right - 12 + i * 3, C.WATER_Y + i, 8, 1))


THEMES = {
    "rooftops": (_rooftops, (150, 108, 92), (220, 176, 128)),
    "courtyard": (_courtyard, (128, 86, 66), (196, 146, 98)),
    "island": (_island, (128, 96, 70), (204, 160, 108)),
}


def build_stage(level, backdrop=None):
    """The stage picture: a toned-down photo from backdrops/ when one is given
    and loads, otherwise the level's code-drawn theme. Platforms on top."""
    surface = pygame.Surface((C.WIDTH, C.HEIGHT))
    painter, body, edge = THEMES[LEVELS[level]["theme"]]
    shade = (72, 48, 56)
    photo = backdrops.stage(backdrop)
    island = "ground" in LEVELS[level]
    if photo and island:
        toned, floor, edge, body, shade = photo
        surface.blit(toned, (0, 0))
        _far_sea(surface, 215)
        _sea(surface)
        _island_body(surface, floor, edge, shade)
    elif photo:
        toned, floor, edge, body, shade = photo
        surface.blit(toned, (0, 0))
        ground = pygame.Surface((C.WIDTH, C.HEIGHT - C.GROUND_Y))
        ground.fill(floor)
        ground.set_alpha(225)  # a hint of the picture shows through the floor
        surface.blit(ground, (0, C.GROUND_Y))
        surface.fill(edge, (0, C.GROUND_Y, C.WIDTH, 4))
        surface.fill(shade, (0, C.GROUND_Y + 4, C.WIDTH, 2))
    else:
        painter(surface)
    for x, y, width in LEVELS[level]["platforms"]:
        surface.fill(body, (x, y, width, 10))
        surface.fill(edge, (x, y, width, 3))
        surface.fill(shade, (x, y + 10, width, 2))
        for bolt in range(x + 8, x + width - 4, 24):
            surface.fill(shade, (bolt, y + 5, 3, 3))
    return surface


class MatchView:
    """Draws a Match. Keeps the purely visual extras: sparks, shake, the
    slowly draining part of the health bars and per-fighter animation clocks."""

    def __init__(self, sprite_set):
        self.sprites = sprite_set
        self.stages = {}
        self.reset()

    def reset(self):
        self.sparks = []  # [x, y, age, color]
        self.particles = []  # [x, y, vx, vy, frames left, color]
        self.rings = []      # [x, y, age]
        self.shake = 0
        self.lightning = len(LIGHTNING)  # frames since the strike; done
        self.quake = 0                   # frames of heavy rumble left
        self.lightning_color = LIGHTNING_COLOR
        self.popup = None                # [words, age, colour]
        self.popup_sparks = []
        self.trail = [float(C.MAX_HEALTH)] * C.MAX_FIGHTERS
        self.frame = 0

    def add_events(self, events):
        for name, x, y in events:
            if name in ("hit", "block"):
                color = (255, 214, 64) if name == "hit" else (96, 214, 255)
                self.sparks.append([x, y, 0, color])
                self.shake = max(self.shake, 5 if name == "hit" else 2)
                if name == "block":
                    self.blue_burst(x, y, 12, 4.0)
            elif name == "parry":
                self.blue_burst(x, y, 34, 6.5)
                self.rings.append([x, y, 0])
                self.shake = max(self.shake, 3)
            elif name == "counter":
                self.blue_burst(x, y, 60, 9.0)
                self.rings.append([x, y, -3])
                self.popup = ["COUNTER!", 0, (20, 90, 180, 220)]
                self.popup_sparks = [[C.WIDTH / 2, 166, math.cos(a) * s, math.sin(a) * s * 0.45,
                                      random.randrange(16, 36), random.choice(BLUES)]
                                     for a, s in ((random.uniform(0, math.tau),
                                                   random.uniform(3.0, 10.0)) for _ in range(50))]
                self.shake = max(self.shake, 8)
            elif name in ("shove", "break"):
                self.blue_burst(x, y, 30 if name == "shove" else 46, 7.0)
                self.shake = max(self.shake, 4)
            elif name == "throw":
                self.sparks.append([x, y, 0, (255, 214, 64)])
                self.shake = max(self.shake, 7)
            elif name == "smash":
                self.lightning_color = LIGHTNING_COLOR
                self.burst(x, y)
            elif name == "splash":
                self.splash(x, y)
            elif name == "ring_out":
                self.popup = [("RING OUT!"), 0, (30, 90, 150, 215)]
                self.popup_sparks = []
            elif name in CALLOUT_TEXT:  # follows its own "smash"
                self.gravity_burst(CALLOUT_TEXT[name], x, y)
            elif name == "round":
                self.trail = [float(C.MAX_HEALTH)] * C.MAX_FIGHTERS

    def blue_burst(self, x, y, count, speed):
        """Blue sparks thrown out from a block, parry or push."""
        for _ in range(count):
            angle, fast = random.uniform(0, math.tau), random.uniform(1.5, speed)
            self.particles.append([x, y, math.cos(angle) * fast, math.sin(angle) * fast - 1.0,
                                   random.randrange(14, 30), random.choice(BLUES)])

    def burst(self, x, y):
        """The big effect for heavy hits: debris, a shockwave and a hard shake."""
        for _ in range(42):
            angle, speed = random.uniform(0, math.tau), random.uniform(2.0, 7.5)
            color = random.choice(((255, 236, 120), (255, 150, 40), (232, 52, 40),
                                   (255, 255, 230)))
            self.particles.append([x, y, math.cos(angle) * speed,
                                   math.sin(angle) * speed - 2.0,
                                   random.randrange(18, 38), color])
        self.rings.append([x, y, 0])
        self.lightning = 0
        self.quake = QUAKE_FRAMES
        self.shake = 0  # the rumble replaces the ordinary jolt

    def splash(self, x, y):
        """Water thrown up where someone fell in."""
        for _ in range(36):
            self.particles.append([x + random.uniform(-10, 10), y,
                                   random.uniform(-2.5, 2.5), random.uniform(-9.0, -3.0),
                                   random.randrange(22, 40),
                                   random.choice(((236, 244, 250), (170, 214, 232),
                                                  (120, 180, 210)))])
        self.rings.append([x, y, 0])
        self.shake = max(self.shake, 6)

    def gravity_burst(self, words, x, y):
        """Violet lightning, debris raining down, and the name of the move."""
        self.lightning_color = GRAVITY_LIGHTNING
        violet = ((196, 110, 255), (120, 60, 230), (110, 230, 255), (255, 255, 255))
        for _ in range(40):
            self.particles.append([x + random.uniform(-30, 30), y - random.uniform(30, 90),
                                   random.uniform(-1.5, 1.5), random.uniform(1.0, 6.0),
                                   random.randrange(20, 40), random.choice(violet)])
        self.rings.append([x, y, -4])
        self.popup = [words, 0, (92, 36, 170, 215)]
        self.popup_sparks = []
        for _ in range(70):
            angle, speed = random.uniform(0, math.tau), random.uniform(3.0, 11.0)
            self.popup_sparks.append([C.WIDTH / 2, 166, math.cos(angle) * speed,
                                      math.sin(angle) * speed * 0.45,
                                      random.randrange(16, 40), random.choice(violet)])

    def _popup(self, surface):
        if not self.popup:
            return
        words, age, color = self.popup
        for x, y, _, _, life, color in self.popup_sparks:
            size = 2 + min(4, life // 8)
            pygame.draw.polygon(surface, color, ((x, y - size), (x + size, y),
                                                 (x, y + size), (x - size, y)))
        # Slams in large, settles, then fades.
        scale = 1 + max(0.0, 1 - age / 7) * 0.6 + (0.08 if 7 <= age < 12 else 0)
        image = pygame.Surface((420, 70), pygame.SRCALPHA)
        middle = (210, 35)
        star = []
        for i in range(32):
            angle = math.tau * i / 32 + age * 0.03
            reach = (1.0 if i % 2 else 0.62)
            star.append((middle[0] + math.cos(angle) * 208 * reach,
                         middle[1] + math.sin(angle) * 34 * reach))
        pygame.draw.polygon(image, color, star)
        text.draw(image, words, middle, 52,
                  (255, 255, 255) if age // 4 % 2 == 0 else (150, 235, 255))
        image = pygame.transform.scale(image, (round(420 * scale), round(70 * scale)))
        image.set_alpha(min(255, (POPUP_FRAMES - age) * 18))
        surface.blit(image, image.get_rect(center=(C.WIDTH // 2, 166)))

    def update(self, match):
        self.frame += 1
        if self.popup:
            self.popup[1] += 1
            if self.popup[1] >= POPUP_FRAMES:
                self.popup = None
        for spark in self.popup_sparks:
            spark[0] += spark[2]
            spark[1] += spark[3]
            spark[2] *= 0.93
            spark[3] *= 0.93
            spark[4] -= 1
        self.popup_sparks = [s for s in self.popup_sparks if s[4] > 0]
        self.lightning = min(len(LIGHTNING), self.lightning + 1)
        self.quake = max(0, self.quake - 1)
        for particle in self.particles:
            particle[0] += particle[2]
            particle[1] += particle[3]
            particle[2] *= 0.94
            particle[3] = particle[3] * 0.94 + 0.3
            particle[4] -= 1
        self.particles = [p for p in self.particles if p[4] > 0]
        for ring in self.rings:
            ring[2] += 1
        self.rings = [r for r in self.rings if r[2] < 14]
        for spark in self.sparks:
            spark[2] += 1
        self.sparks = [s for s in self.sparks if s[2] < 12]
        self.shake = max(0, self.shake - 1)
        for i, fighter in enumerate(match.fighters):
            self.trail[i] = max(fighter.health, self.trail[i] - 0.5)

    def offset(self):
        """How far the picture is knocked out of place this frame."""
        if self.quake:
            strength = QUAKE_PIXELS * self.quake / QUAKE_FRAMES
            age = QUAKE_FRAMES - self.quake
            return (round(math.sin(age * 1.9) * strength * 0.6),
                    round(math.cos(age * 1.3) * strength))
        return ((self.shake if self.frame % 2 else -self.shake) // 2, 0)

    def draw(self, surface, match, labels=C.NAMES, banner=True):
        key = (match.level, match.backdrop)
        if key not in self.stages:
            self.stages[key] = build_stage(*key)
        world = pygame.Surface((C.WIDTH, C.HEIGHT))
        world.blit(self.stages[key], (0, 0))
        for i, fighter in enumerate(match.fighters):
            self._shadow(world, match, fighter)
        for i, fighter in enumerate(match.fighters):
            if fighter.safe and fighter.safe // 4 % 2 == 0:
                continue  # blinking: just came back from the sea
            attack = C.ATTACKS.get(fighter.state)
            index = sprites.frame_index(fighter.state, fighter.timer, attack)
            # Solid red at first, then blinking.
            red = fighter.flash > C.FLASH_FRAMES // 2 or fighter.flash // 3 % 2 == 1
            self._motion(world, fighter, attack)
            self.sprites.draw(world, i, fighter.state, fighter.facing, index,
                              fighter.x, fighter.y, color=match.color(i),
                              flash=("gravity" if fighter.gravity_flash else "heavy")
                              if fighter.flash and red else None)
        for x, y, age, color in self.sparks:
            inner, outer = 2 + age, 9 + age * 2
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
                pygame.draw.line(world, color, (x + dx * inner, y + dy * inner),
                                 (x + dx * outer, y + dy * outer), 3 if age < 6 else 1)
        for x, y, age in self.rings:
            if age >= 0:
                pygame.draw.circle(world, (255, 250, 220), (round(x), round(y)), 10 + age * 6,
                                   max(1, 6 - age // 2))
        for x, y, _, _, life, color in self.particles:
            size = 2 + min(4, life // 7)
            world.fill(color, (round(x) - size // 2, round(y) - size // 2, size, size))
        # Drawn twice so a shaken picture never shows bare edges.
        surface.blit(world, (0, 0))
        surface.blit(world, self.offset())
        if self.lightning < len(LIGHTNING):
            veil = pygame.Surface((C.WIDTH, C.HEIGHT))
            veil.fill(self.lightning_color)
            veil.set_alpha(LIGHTNING[self.lightning])
            surface.blit(veil, (0, 0))
        self._hud(surface, match, labels)
        if banner:
            self._banner(surface, match)
        self._popup(surface)

    def _motion(self, surface, fighter, attack):
        """The sweeping arc of a roundhouse, and speed lines behind a leap."""
        x, y, facing = fighter.x, fighter.y, fighter.facing
        if fighter.state == "roundhouse":
            age = fighter.timer - 2
            if not 0 <= age < 14:
                return
            # From behind the fighter, over the head, down in front.
            head = min(1.0, age / 7)
            tail = max(0.0, (age - 5) / 9)
            for radius, color, width in ((70, (232, 52, 40), 9), (63, (255, 170, 50), 7),
                                         (57, (255, 246, 200), 4)):
                points = []
                for step in range(13):
                    t = tail + (head - tail) * step / 12
                    angle = math.radians(195 - 210 * t)
                    points.append((x + facing * math.cos(angle) * radius * 1.15,
                                   y - 50 - math.sin(angle) * radius * 0.8))
                if head > tail:
                    pygame.draw.lines(surface, color, False, points, width)
        elif fighter.state == "dive_bomb" and fighter.timer >= attack["startup"]:
            for i, dx in enumerate((-14, -4, 6, 16)):  # streaks above the cannonball
                top = y - 70 - i % 2 * 12
                pygame.draw.line(surface, (255, 246, 200), (x + dx, top), (x + dx, top - 30), 3)
        elif attack and "active" not in attack:
            for i, height in enumerate((70, 52, 36, 20)):
                start = x - facing * (26 + i % 2 * 10)
                pygame.draw.line(surface, (255, 246, 200), (start, y - height),
                                 (start - facing * 34, y - height), 3)

    def _shadow(self, surface, match, fighter):
        floor = C.GROUND_Y if match.over_ground(fighter.x) else C.HEIGHT * 2
        for x, y, width in match.platforms:
            if x - 8 <= fighter.x <= x + width + 8 and fighter.y <= y < floor:
                floor = y
        if floor > C.HEIGHT or fighter.y > floor:
            return
        size = max(12, 40 - int(floor - fighter.y) // 5)
        shade = pygame.Surface((size, 6), pygame.SRCALPHA)
        pygame.draw.ellipse(shade, (20, 10, 30, 90), shade.get_rect())
        surface.blit(shade, (round(fighter.x) - size // 2, floor - 2))

    def _slots(self, count):
        """(left, width, mirrored) of each fighter's health bar. Two fighters
        get the classic left/right bars; more share the top of the screen."""
        if count <= 2:
            return [(14, 250, False), (C.WIDTH - 264, 250, True)][:count]
        gap = 10
        width = (C.WIDTH - 28 - gap * (count - 1)) // count
        return [(14 + i * (width + gap), width, False) for i in range(count)]

    def _hud(self, surface, match, labels):
        bar_h, top = 16, 12
        slots = self._slots(len(match.fighters))
        size = 20 if len(match.fighters) <= 2 else 16  # four names share the top
        for i, fighter in enumerate(match.fighters):
            left, bar_w, mirrored = slots[i]
            surface.fill((30, 16, 32), (left - 3, top - 3, bar_w + 6, bar_h + 6))
            surface.fill((240, 226, 196), (left - 1, top - 1, bar_w + 2, bar_h + 2))
            surface.fill((70, 40, 52), (left, top, bar_w, bar_h))
            health_color = (86, 204, 96) if fighter.health > 50 else (
                (240, 190, 50) if fighter.health > 25 else (228, 66, 62))
            for value, color in ((self.trail[i] if i < len(self.trail) else fighter.health,
                                  (232, 120, 96)), (fighter.health, health_color)):
                width = round(bar_w * value / C.MAX_HEALTH)
                # Remaining health stays against the outer edge of the screen.
                x = left + bar_w - width if mirrored else left
                surface.fill(color, (x, top, width, bar_h))
            # A swatch of the fighter's colour, so four fighters are easy to tell apart.
            swatch = (left + bar_w - 8, top + bar_h + 6) if mirrored else (left, top + bar_h + 6)
            surface.fill((30, 16, 32), (*swatch, 8, 12))
            surface.fill(match.color(i), (swatch[0] + 1, swatch[1] + 1, 6, 10))
            label = labels[i] if i < len(labels) else C.NAMES[i]
            if mirrored:
                text.draw(surface, label, (left + bar_w - 12, top + bar_h + 6), size, anchor="topright")
            else:
                text.draw(surface, label, (left + 12, top + bar_h + 6), size, anchor="topleft")
            if match.free:  # knockouts scored, on the inner side
                score = f"KO {fighter.kos}"
                if mirrored:
                    text.draw(surface, score, (left, top + bar_h + 6), size, (255, 214, 64),
                              anchor="topleft")
                else:
                    text.draw(surface, score, (left + bar_w, top + bar_h + 6), size,
                              (255, 214, 64), anchor="topright")
            for n in range(match.rounds_to_win):
                px = left + 8 + n * 14 if mirrored else left + bar_w - 8 - n * 14
                pygame.draw.circle(surface, (30, 16, 32), (px, top + bar_h + 12), 6)
                pygame.draw.circle(surface, (255, 214, 64) if n < fighter.wins else (150, 130, 140),
                                   (px, top + bar_h + 12), 4)
            if i not in match.dummies:  # dummies never dash or leap
                meter = min(112, bar_w)
                meter_left = left + bar_w - meter if mirrored else left
                self._dash_meter(surface, fighter, meter_left, meter)
                self._air_meter(surface, fighter, meter_left, meter)
                if fighter.streak:
                    ready = fighter.streak >= C.PARRY_STREAK - 1
                    words = "COUNTER READY" if ready else \
                        f"PARRY {fighter.streak}/{C.PARRY_STREAK}"
                    surface.fill((30, 16, 32), (meter_left - 2, 85, meter + 4, 17))
                    text.draw(surface, words, (meter_left + meter // 2, 94), 18,
                              (96, 214, 255) if not ready else (170, 236, 255))
        seconds = -(-match.time_left // C.FPS)
        clock = str(seconds) if match.round_seconds else "--"
        if len(match.fighters) <= 2:
            text.draw(surface, clock, (C.WIDTH // 2, 22), 38)
        else:
            text.draw(surface, clock, (C.WIDTH // 2, 100), 30)

    def _dash_meter(self, surface, fighter, left, width):
        """Dashes left, or the seconds until they come back."""
        top = 49
        surface.fill((30, 16, 32), (left - 2, top - 2, width + 4, 17))
        if fighter.dash_cooldown:
            ready = 1 - fighter.dash_cooldown / C.DASH_COOLDOWN
            surface.fill((70, 40, 52), (left, top, width, 13))
            surface.fill((70, 104, 150), (left, top, round(width * ready), 13))
            seconds = -(-fighter.dash_cooldown // C.FPS)
            text.draw(surface, f"DASH IN {seconds}s", (left + width // 2, top + 7), 18)
        else:
            text.draw(surface, "DASH", (left + 6, top + 7), 18, anchor="midleft")
            block = (width - 54) // C.DASH_CHARGES
            for n in range(C.DASH_CHARGES):
                color = (96, 214, 255) if n < fighter.dashes else (90, 70, 90)
                surface.fill(color, (left + 48 + n * (block + 2), top + 2, block, 9))

    def _air_meter(self, surface, fighter, left, width):
        """Whether the running jump punch / flying kick is ready."""
        top = 68
        surface.fill((30, 16, 32), (left - 2, top - 2, width + 4, 17))
        ready = 1 - fighter.air_cooldown / C.AIR_COOLDOWN
        color = (190, 120, 40) if not fighter.air_cooldown else (96, 70, 100)
        surface.fill((70, 40, 52), (left, top, width, 13))
        surface.fill(color, (left, top, round(width * ready), 13))
        label = "AIR HIT READY" if not fighter.air_cooldown else \
            f"AIR HIT IN {-(-fighter.air_cooldown // C.FPS)}s"
        if width < 100:
            label = "AIR READY" if not fighter.air_cooldown else \
                f"AIR {-(-fighter.air_cooldown // C.FPS)}s"
        text.draw(surface, label, (left + width // 2, top + 7), 18)

    def _banner(self, surface, match):
        message = None
        if match.phase == "intro":
            message = f"ROUND {match.round}" if match.phase_timer < C.INTRO_FRAMES * 0.65 else "READY"
        elif match.phase == "fight" and match.phase_timer < 40:
            message = "FIGHT!"
        elif match.phase == "round_over":
            if match.round_winner is None:
                message = "DRAW"
            elif min(f.health for f in match.fighters) == 0:
                message = "K.O.!"
            else:
                message = "TIME!"
        if message:
            text.draw(surface, message, (C.WIDTH // 2, 112), 64, (255, 224, 96))
