"""The close-up dialogue screen: both fighters from the chest up, split by a
lightning bolt, saying their lines in turn."""

import logging

import pygame

from . import config as C
from . import sprites, text, voice
from .menus import CREAM, GOLD, Scene

# The bolt, from the top of the screen to the bottom.
BOLT = ((390, -10), (322, 128), (366, 132), (292, 252), (334, 256), (250, 370))
SIDES = ((84, 118, 150), (178, 104, 92))  # behind BLACK, behind WHITE

LEAD_IN = 36          # frames before the first line
GAP = 24              # between lines
SILENT_LINE = 72      # how long a speaker without a clip holds the screen
TAIL = 30
SKIP_AFTER = 15       # so the key that opened the scene does not skip it
MUSIC_DUCK = 0.25     # music volume while voices play, as a share of normal


def portrait(player):
    """A chest-up silhouette, 240x260, facing toward the middle."""
    surface = pygame.Surface((240, 260), pygame.SRCALPHA)
    color = sprites.COLORS[player]
    pygame.draw.ellipse(surface, color, (14, 160, 196, 130))      # shoulders
    pygame.draw.rect(surface, color, (22, 214, 180, 50))          # chest
    pygame.draw.rect(surface, color, (86, 122, 54, 66), border_radius=18)  # neck
    pygame.draw.ellipse(surface, color, (58, 22, 112, 132))       # head
    pygame.draw.polygon(surface, color, ((156, 68), (184, 102), (160, 108)))  # nose
    pygame.draw.ellipse(surface, color, (98, 104, 72, 52))        # jaw
    if player == 1:
        surface = pygame.transform.flip(surface, True, False)
    return surface


def bolt_offset(points, dx):
    return [(x + dx, y) for x, y in points]


def draw_backdrop(surface, frame, speaker):
    """Two coloured halves and the lightning. The listener's half is dimmed."""
    surface.fill(SIDES[1])
    pygame.draw.polygon(surface, SIDES[0], [(-10, -10), *BOLT, (-10, 370)])
    # Speed lines behind each character
    for i in range(9):
        y = (i * 47 + frame * 2) % 400 - 20
        pygame.draw.line(surface, (100, 136, 168), (0, y), (130 - i * 9, y), 3)
        pygame.draw.line(surface, (194, 122, 106), (C.WIDTH, y), (C.WIDTH - 130 + i * 9, y), 3)
    if speaker is not None:
        shade = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
        listener = [(-10, -10), *BOLT, (-10, 370)] if speaker == 1 else \
            [(650, -10), *BOLT, (650, 370)]
        pygame.draw.polygon(shade, (20, 10, 30, 90), listener)
        surface.blit(shade, (0, 0))


def draw_bolt(surface, frame):
    flicker = 2 if frame // 4 % 5 == 0 else 0
    for width, color in ((26 + flicker * 2, (40, 20, 50)), (18 + flicker, (255, 214, 64)),
                         (6, (255, 252, 224))):
        for start, end in zip(BOLT, BOLT[1:]):
            pygame.draw.line(surface, color, start, end, width)
        for point in BOLT:
            pygame.draw.circle(surface, color, point, width // 2)


class DialogueScene(Scene):
    music_bar = False  # a game screen: no now playing line
    def __init__(self, app, scene, done):
        super().__init__(app)
        self.scene = scene
        self.done = done
        self.frame = 0
        self.finished = False
        self.channel = None
        self.portraits = [portrait(0), portrait(1)]
        self.parts = self.timeline(scene)  # (start, end, speaker, sound, levels)
        self.length = self.parts[-1][1] + TAIL
        app.audio.music_volume(MUSIC_DUCK)

    def timeline(self, scene):
        """Who speaks when. A speaker with no clip still gets a short beat."""
        order = [line["speaker"] for line in scene.lines]
        order += [s for s in (0, 1) if s not in order]
        if not scene.lines:
            order = [0, 1]
        parts, start = [], LEAD_IN
        for speaker in order:
            sound, levels, length = None, [], SILENT_LINE
            path = scene.clip(speaker)
            if path and pygame.mixer.get_init():
                try:
                    sound = voice.load_trimmed(path)
                    seconds = min(sound.get_length(), C.MAX_LINE_SECONDS)
                    length = max(1, round(seconds * C.FPS))
                    levels = voice.loudness(sound)
                except (pygame.error, OSError):
                    logging.warning("Could not play %s", path, exc_info=True)
                    sound = None
            parts.append((start, start + length, speaker, sound, levels))
            start += length + GAP
        return parts

    def current(self):
        for part in self.parts:
            if part[0] <= self.frame < part[1]:
                return part
        return None

    def update(self):
        self.frame += 1
        for start, end, speaker, sound, _ in self.parts:
            if self.frame == start and sound:
                sound.set_volume(self.app.options["sfx_volume"] / 10)
                self.channel = sound.play(maxtime=int(C.MAX_LINE_SECONDS * 1000))
        if self.frame >= self.length:
            self.finish()

    def handle(self, event):
        skip = event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
        click = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
        if (skip or click) and self.frame >= SKIP_AFTER:
            self.finish()

    def finish(self):
        if not self.finished:
            self.finished = True
            self.done()

    def close(self):
        if self.channel:
            self.channel.stop()
        self.app.audio.music_volume(1.0)  # music back to its normal volume
        self.app.audio.apply()

    def draw(self, surface):
        part = self.current()
        speaker = part[2] if part else None
        draw_backdrop(surface, self.frame, speaker)
        slide = max(0, 1 - self.frame / 24) ** 2 * 300  # both slide in
        for player, image in enumerate(self.portraits):
            level = 0.0
            if speaker == player:
                index = self.frame - part[0]
                if part[4]:
                    level = part[4][index] if index < len(part[4]) else 0.0
            x = 40 - slide if player == 0 else C.WIDTH - 280 + slide
            surface.blit(image, (round(x), 104 - round(level * 9)))
            if level > 0.08:  # sound waves by the mouth
                mouth = (x + 196, 206) if player == 0 else (x + 44, 206)
                for ring in range(1, 2 + int(level * 2.5)):
                    rect = pygame.Rect(0, 0, ring * 20, ring * 30)
                    rect.center = (round(mouth[0]), mouth[1])
                    start = -0.8 if player == 0 else 2.34
                    pygame.draw.arc(surface, CREAM, rect, start, start + 1.6, 3)
        draw_bolt(surface, self.frame)
        for player, (x, anchor) in enumerate(((16, "bottomleft"), (C.WIDTH - 16, "bottomright"))):
            plate = pygame.Rect(0, C.HEIGHT - 46, 136, 40)
            if player == 0:
                plate.left = x - 8
            else:
                plate.right = x + 8
            pygame.draw.rect(surface, (40, 20, 50), plate, border_radius=6)
            text.draw(surface, C.NAMES[player], (x, C.HEIGHT - 10), 46,
                      GOLD if speaker == player else CREAM, anchor=anchor)
        text.draw(surface, self.scene.name, (16, 14), 22, anchor="topleft")
        text.draw(surface, "Enter to skip", (C.WIDTH - 16, 14), 22, anchor="topright")
        fade = self.length - self.frame
        if fade < 18:
            veil = pygame.Surface((C.WIDTH, C.HEIGHT))
            veil.set_alpha(max(0, min(255, 255 - fade * 14)))
            surface.blit(veil, (0, 0))
