"""Owns the window, the main loop and the current screen."""

import ctypes
import logging
import os
import sys

import pygame

from . import audio, config as C, menus, scenes, settings, sprites, text

WINDOWED_SIZE = (1280, 720)


class App:
    def __init__(self, options=None):
        if sys.platform == "win32":
            try:  # use the real screen resolution, without Windows' blurry scaling
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except (AttributeError, OSError):
                pass
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        pygame.display.set_caption(C.TITLE)
        self.options = options or settings.load()
        self.window = None
        self.open_window()
        self.canvas = pygame.Surface((C.WIDTH, C.HEIGHT))
        try:
            os.makedirs(C.MUSIC_DIR, exist_ok=True)
        except OSError:
            logging.warning("Could not create the music folder", exc_info=True)
        self.audio = audio.Audio(self.options)
        self.sprites = sprites.SpriteSet()
        self.scenes = scenes.Library()
        self.clock = pygame.time.Clock()
        self.frame_count = 0      # frames drawn so far (menu animations use it)
        self.menu_snapshot = None  # the last menu page's choices, for the reel
        self.music_buttons = {}    # where the clickable music buttons are
        self.quit_at = 0           # the frame the QUIT punch finishes on
        self.color_wheels = {}     # the fighter boxes' colour buttons (main menu screens)
        self.tapped = set()  # keys that went down this frame
        self.message = ("", 0)
        self.running = True
        self.scene = menus.Splash(self)

    def open_window(self, fullscreen=None):
        if fullscreen is None:
            fullscreen = self.options["fullscreen"]
        if fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            desktop = pygame.display.get_desktop_sizes()[0]
            size = (min(WINDOWED_SIZE[0], desktop[0]), min(WINDOWED_SIZE[1], desktop[1] - 80))
            self.window = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.mouse.set_visible(True)

    def viewport(self):
        """Where the canvas sits in the window, keeping its 16:9 shape."""
        width, height = self.window.get_size()
        scale = min(width / C.WIDTH, height / C.HEIGHT)
        rect = pygame.Rect(0, 0, max(1, round(C.WIDTH * scale)), max(1, round(C.HEIGHT * scale)))
        rect.center = (width // 2, height // 2)
        return rect

    def to_canvas(self, pos):
        view = self.viewport()
        return ((pos[0] - view.x) * C.WIDTH / view.w, (pos[1] - view.y) * C.HEIGHT / view.h)

    def go(self, scene):
        self.scene.close()
        self.scene = scene

    def quit(self):
        self.running = False

    def quit_with_a_punch(self):
        """The QUIT button: a heavy punch, then the game closes once it lands."""
        self.audio.sfx("quit_punch")
        self.quit_at = self.frame_count + 30  # half a second to hear it

    def toast(self, message):
        self.message = (message, C.FPS * 4)

    def add_music(self, paths):
        added = audio.import_files(paths)
        self.audio.rescan()
        if added:
            self.audio.play(added[0])
            self.toast(f"Added {len(added)} track(s)")
        else:
            self.toast("No music added. Use MP3, OGG, WAV or FLAC files.")

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.quit()
            return
        if event.type == pygame.DROPFILE:
            self.add_music([event.file])
            return
        if event.type == pygame.WINDOWFOCUSGAINED:
            # Pick up files the player copied into the music folder meanwhile.
            self.audio.rescan()
            self.audio.apply()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.color_wheels:
            pos = self.to_canvas(event.pos)
            for player, rect in self.color_wheels.items():
                if rect.collidepoint(pos):
                    self.audio.sfx("menu")
                    self.go(menus.ColorPage(self, player))
                    return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.music_buttons:
            pos = self.to_canvas(event.pos)
            for action, rect in self.music_buttons.items():
                if rect.collidepoint(pos):
                    key = {"mute": pygame.K_F6, "previous": pygame.K_F7, "next": pygame.K_F8,
                           "shuffle": pygame.K_F9, "repeat": pygame.K_F10}[action]
                    self.music_key(key)
                    return
        if event.type == pygame.KEYDOWN:
            # Force quit from anywhere: Ctrl + Shift + Q
            if event.key == pygame.K_q and getattr(event, "mod", 0) & pygame.KMOD_CTRL \
                    and event.mod & pygame.KMOD_SHIFT:
                self.quit()
                return
            if event.key == pygame.K_F11:
                self.options["fullscreen"] = not self.options["fullscreen"]
                settings.save(self.options)
                self.open_window()
                return
            if self.music_key(event.key):
                return
            self.tapped.add(event.key)
        self.audio.handle(event)
        self.scene.handle(event)

    # The keyboard's own media keys (SDL key codes; pygame has no names for them)
    AUDIO_NEXT, AUDIO_PREV, AUDIO_PLAY, AUDIO_MUTE = 0x40000102, 0x40000103, 0x40000105, 0x40000106
    MUSIC_KEYS = {
        pygame.K_F6: "mute", AUDIO_MUTE: "mute", AUDIO_PLAY: "mute",
        pygame.K_F7: "previous", AUDIO_PREV: "previous",
        pygame.K_F5: "next", pygame.K_F8: "next", AUDIO_NEXT: "next",
        pygame.K_F9: "shuffle", pygame.K_F10: "repeat",
    }

    def music_key(self, key):
        """F6 mute/unmute, F7 previous, F8 (or F5) next, F9 reshuffle, F10
        repeat all/one/off, plus the keyboard's own media keys. True if the key
        was one of them."""
        action = self.MUSIC_KEYS.get(key)
        if not action:
            return False
        if getattr(self.scene, "busy", False):  # recording: keep the music out
            return True
        sound = self.audio
        if action == "mute":
            self.toast("Music muted" if sound.toggle_mute() else "Music on")
            return True
        if action == "repeat":
            mode = sound.cycle_repeat()
            self.toast({"all": "Repeat all", "one": "Repeat this song", "off": "Repeat off"}[mode])
            return True
        if action == "shuffle":
            count = sound.reshuffle()
            self.toast(f"Reshuffled {count} songs" if count else "No music added yet")
            return True
        sound.rescan()
        if not sound.tracks:
            self.toast("No music added yet")
        elif not self.options["music_on"]:
            self.toast("Music is off (Settings > Audio)")
        else:
            sound.previous() if action == "previous" else sound.next()
            if sound.current:
                self.toast("Now playing: " + os.path.splitext(sound.current)[0][:40])
        return True

    def frame(self):
        self.frame_count += 1
        self.tapped.clear()
        for event in pygame.event.get():
            self.handle(event)
        self.scene.update()
        if self.quit_at and self.frame_count >= self.quit_at:
            self.quit()
        self.color_wheels = {}  # the main menu screens put them back as they draw
        self.scene.draw(self.canvas)
        if getattr(self.scene, "music_bar", True):
            menus.draw_music_bar(self.canvas, self)
        else:
            self.music_buttons = {}
        message, frames = self.message
        if frames:
            self.message = (message, frames - 1)
            box = text.render(message, 22, (255, 255, 255)).get_rect(center=(C.WIDTH // 2, 340))
            self.canvas.fill((30, 16, 32), box.inflate(16, 8))
            text.draw(self.canvas, message, box.center, 22)
        self.window.fill((0, 0, 0))
        view = self.viewport()
        self.window.blit(pygame.transform.scale(self.canvas, view.size), view)
        pygame.display.flip()

    def run(self):
        try:
            while self.running:
                self.frame()
                self.clock.tick(C.FPS)
        finally:
            self.scene.close()
            settings.save(self.options)
            pygame.quit()


def run():
    App().run()
