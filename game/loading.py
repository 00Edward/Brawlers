"""Loading screens: the backdrop photo at full strength, the stage name and a
tip, with a bar that fills before the fight is revealed.

Practice gets its own short LoadingScene. Versus and LAN fights draw the same
picture over the start of round 1's intro instead (see FightScene.curtain), so
both LAN players see it for exactly the same frames."""

import pygame

from . import backdrops, config as C, text
from .levels import LEVELS
from .menus import CREAM, DIM, GOLD, MainMenu, MuteButton, Scene, backdrop as plain_backdrop

INK = (30, 16, 32)
LOADING_FRAMES = 110  # the Practice loading screen
SKIP_AFTER = 20       # Enter skips it after this many frames
FADE_FRAMES = 14      # the picture fades away over the fight
CURTAIN_FRAMES = 72   # versus / LAN: frames of round 1's intro it covers
PANEL_HEIGHT = 132

_panel = None


def _shadow_panel():
    """Dark at the bottom, clear at the top, so the words are readable on any picture."""
    global _panel
    if _panel is None:
        _panel = pygame.Surface((C.WIDTH, PANEL_HEIGHT), pygame.SRCALPHA)
        for y in range(PANEL_HEIGHT):
            alpha = round(235 * min(1.0, y / (PANEL_HEIGHT * 0.7)) ** 1.4)
            _panel.fill((*INK, alpha), (0, y, C.WIDTH, 1))
    return _panel


def draw(surface, backdrop, level, mode, progress, alpha=255, hint=""):
    layer = pygame.Surface((C.WIDTH, C.HEIGHT))
    picture = backdrops.art(backdrop)
    if picture:
        layer.blit(picture, (0, 0))
    else:
        plain_backdrop(layer)
    layer.blit(_shadow_panel(), (0, C.HEIGHT - PANEL_HEIGHT))
    text.draw(layer, "MONO BRAWL", (16, 14), 30, GOLD, anchor="topleft")
    place = backdrops.title(backdrop)
    text.draw(layer, f"{mode}  -  {place}" if place else mode, (18, 266), 20, DIM,
              anchor="midleft")
    text.draw(layer, LEVELS[level]["name"], (15, 296), 56, CREAM, anchor="midleft")
    text.draw(layer, "TIP: " + backdrops.tip(backdrop), (18, 331), 18, CREAM,
              anchor="midleft")
    status = "READY" if progress >= 1 else "LOADING" + "." * (int(progress * 14) % 4)
    text.draw(layer, status, (C.WIDTH - 16, 298), 28, GOLD, anchor="midright")
    if hint:
        text.draw(layer, hint, (C.WIDTH - 16, 331), 18, DIM, anchor="midright")
    layer.fill(INK, (0, C.HEIGHT - 5, C.WIDTH, 5))
    layer.fill(GOLD, (0, C.HEIGHT - 4, round(C.WIDTH * max(0.0, min(1.0, progress))), 3))
    if alpha < 255:
        layer.set_alpha(max(0, round(alpha)))
    surface.blit(layer, (0, 0))


class LoadingScene(Scene):
    """Shown before Practice. start(backdrop) returns the fight scene."""

    music_bar = False  # a game screen: no now playing line

    def __init__(self, app, level, mode, start, backdrop=None):
        super().__init__(app)
        self.level, self.mode, self.start = level, mode, start
        self.backdrop = backdrop or backdrops.pick()
        self.frame = 0
        self.done = False
        self.mute = MuteButton(app)

    def update(self):
        if self.frame == 0:
            backdrops.stage(self.backdrop)  # the real loading: decode and tone it now
        self.frame += 1
        if self.frame >= LOADING_FRAMES:
            self.finish()

    def handle(self, event):
        if self.mute.handle(event):
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.done = True
            self.app.go(MainMenu(self.app))
        elif self.frame >= SKIP_AFTER and (
                event.type == pygame.KEYDOWN
                and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
                or event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            self.finish()

    def finish(self):
        if not self.done:
            self.done = True
            self.app.go(self.start(self.backdrop))

    def draw(self, surface):
        progress = self.frame / (LOADING_FRAMES - 1)
        draw(surface, self.backdrop, self.level, self.mode, progress,
             hint="Enter to skip" if self.frame >= SKIP_AFTER else "")
        self.mute.draw(surface)
