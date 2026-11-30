"""Your music (from the music folder) and small synthesized sound effects.

If there is no sound device every call here quietly does nothing.
"""

import array
import logging
import math
import os
import random
import shutil

import pygame

from . import config as C
from . import scenes, settings, voice

MUSIC_TYPES = (".mp3", ".ogg", ".wav", ".flac")
TRACK_END = pygame.USEREVENT + 1
_MADE = {}  # (rate, channels) -> {name: sound data}, so effects are generated once


def list_tracks(folder=C.MUSIC_DIR):
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted((n for n in names if n.lower().endswith(MUSIC_TYPES)), key=str.lower)


def import_files(paths, folder=C.MUSIC_DIR):
    """Copy music files into the music folder. Returns the names added."""
    added = []
    for path in paths:
        name = os.path.basename(path)
        if not name.lower().endswith(MUSIC_TYPES) or not os.path.isfile(path):
            continue
        try:
            os.makedirs(folder, exist_ok=True)
            target = os.path.join(folder, name)
            if not os.path.exists(target):
                shutil.copyfile(path, target)
            added.append(name)
        except OSError:
            logging.warning("Could not add %s", path, exc_info=True)
    return added


class Audio:
    def __init__(self, options, folder=C.MUSIC_DIR):
        self.options = options
        self.folder = folder
        self.tracks = []
        self.current = None     # file name of the track that is playing
        self.history = []       # tracks played before this one, for Previous
        self.muted = bool(options.get("muted"))  # music silenced (the track keeps going)
        self.duck = 1.0         # share of the music volume (dialogue scenes lower it)
        self.sounds = {}
        self.voice = None       # the callout being spoken
        self.callouts = {}      # key -> ((path, size, modified), Sound) ready to play
        self.ok = pygame.mixer.get_init() is not None
        if self.ok:
            pygame.mixer.set_num_channels(16)  # room for voices over busy fights
            pygame.mixer.music.set_endevent(TRACK_END)
            self._make_sounds()
        self.rescan()
        # The chosen opening track always starts the game, shuffle or not.
        opening = options.get("opening_track")
        if opening in self.tracks and options["music_on"]:
            self.play(opening)
        self.apply()

    def rescan(self):
        self.tracks = list_tracks(self.folder)

    def apply(self):
        """Bring playback in line with the settings."""
        if not self.ok:
            return
        self.music_volume()
        for sound in self.sounds.values():
            sound.set_volume(self.options["sfx_volume"] / 10)
        if not self.options["music_on"]:
            self.stop()
        elif self.current is None:
            self.next()

    def music_volume(self, duck=None):
        """Set the music's loudness from the settings, the mute button and
        any ducking. duck=None keeps the current ducking."""
        if duck is not None:
            self.duck = duck
        if self.ok:
            level = 0.0 if self.muted else self.options["music_volume"] / 10 * self.duck
            pygame.mixer.music.set_volume(level)

    def toggle_mute(self):
        """Mute or unmute; remembered for the next time the game opens."""
        self.muted = not self.muted
        self.options["muted"] = self.muted
        settings.save(self.options)
        self.music_volume()
        return self.muted

    def stop(self):
        if self.ok:
            pygame.mixer.music.stop()
        self.current = None

    def play(self, name, remember=True):
        if not self.ok or not self.options["music_on"]:
            return False
        try:
            pygame.mixer.music.load(os.path.join(self.folder, name))
            pygame.mixer.music.play()
        except (pygame.error, OSError):
            logging.warning("Could not play %s", name, exc_info=True)
            self.current = None
            return False
        if remember and self.current and self.current != name:
            self.history = (self.history + [self.current])[-50:]
        self.current = name
        return True

    def next(self, step=1):
        """Play the next (or with step=-1 the previous) track, skipping any
        file that will not play."""
        if not self.tracks:
            self.stop()
            return
        if self.options["shuffle"] and len(self.tracks) > 1:
            order = [t for t in self.tracks if t != self.current]
            random.shuffle(order)
        else:
            if self.current in self.tracks:
                start = self.tracks.index(self.current) + step
            else:
                start = 0
            order = [self.tracks[(start + i * step) % len(self.tracks)]
                     for i in range(len(self.tracks))]
        for name in order:
            if self.play(name):
                return
        self.current = None

    def previous(self):
        """Go back to the track played before this one (even when shuffled)."""
        while self.history:
            name = self.history.pop()
            if name in self.tracks and self.play(name, remember=False):
                return
        self.next(-1)

    def handle(self, event):
        if event.type == TRACK_END and self.current is not None \
                and not pygame.mixer.music.get_busy():
            self.next()

    # ------------------------------------------------------------ effects
    def _make_sounds(self):
        rate, _, channels = pygame.mixer.get_init()
        rng = random.Random(3)

        def make(seconds, start, end, noise, level):
            total = int(rate * seconds)
            samples = array.array("h")
            phase = 0.0
            for i in range(total):
                t = i / total
                phase += 2 * math.pi * (start + (end - start) * t) / rate
                wave = 1.0 if math.sin(phase) > 0 else -1.0
                value = wave * (1 - noise) + rng.uniform(-1, 1) * noise
                sample = int(value * level * (1 - t) ** 2 * 32767)
                samples.extend([sample] * channels)
            return samples.tobytes()

        def reel(clicks, seconds, ding):
            """A slot machine reel: clicks that slow down, then a ding."""
            total = int(rate * seconds)
            wave = [0.0] * total
            span = total * (0.7 if ding else 0.95)
            for k in range(clicks):
                start = int(span * (k / clicks) ** 1.5)
                length = int(rate * 0.006)
                pitch = 1800 + k * 60
                for i in range(length):
                    if start + i < total:
                        square = 1.0 if math.sin(2 * math.pi * pitch * i / rate) > 0 else -1.0
                        wave[start + i] += square * 0.22 * (1 - i / length)
            if ding:
                start = int(total * 0.72)
                for i in range(total - start):
                    t = i / rate
                    tone = math.sin(2 * math.pi * 1320 * t) + 0.4 * math.sin(2 * math.pi * 2640 * t)
                    wave[start + i] += tone * 0.16 * math.exp(-t * 14)
            samples = array.array("h")
            for value in wave:
                samples.extend([int(max(-1.0, min(1.0, value)) * 32767)] * channels)
            return samples.tobytes()

        key = (rate, channels)
        if key in _MADE:  # generating them is slow; once per run is enough
            self.sounds = {name: pygame.mixer.Sound(buffer=data) for name, data in _MADE[key].items()}
            return
        try:
            made = {
                "reel": reel(11, 0.46, True),
                "reel_back": reel(6, 0.22, False),
                "punch": make(0.09, 500, 200, 0.8, 0.18),
                "kick": make(0.14, 300, 90, 0.8, 0.2),
                "sweep": make(0.18, 240, 60, 0.9, 0.24),
                "roundhouse": make(0.24, 520, 70, 0.75, 0.3),
                "jump_punch": make(0.2, 300, 700, 0.6, 0.24),
                "flying_kick": make(0.28, 700, 150, 0.6, 0.28),
                "gravity_punch": make(0.6, 900, 40, 0.25, 0.4),
                "gravity_kick": make(0.7, 800, 30, 0.25, 0.4),
                "smash": make(0.42, 110, 30, 0.45, 0.6),
                "splash": make(0.5, 160, 60, 0.95, 0.35),
                "ring_out": make(0.4, 520, 220, 0.1, 0.2),
                "hit": make(0.18, 180, 50, 0.55, 0.45),
                "parry": make(0.16, 1400, 1800, 0.05, 0.22),
                "counter": make(0.45, 900, 1900, 0.1, 0.3),
                "shove": make(0.16, 260, 120, 0.85, 0.3),
                "push": make(0.08, 420, 300, 0.9, 0.12),
                "grab": make(0.1, 320, 260, 0.4, 0.22),
                "throw": make(0.3, 200, 60, 0.6, 0.4),
                "break": make(0.25, 700, 240, 0.5, 0.3),
                "uppercut": make(0.14, 380, 900, 0.7, 0.2),
                "dive_bomb": make(0.3, 1000, 120, 0.7, 0.22),
                "block": make(0.1, 900, 700, 0.15, 0.2),
                "jump": make(0.12, 220, 520, 0.0, 0.12),
                "dash": make(0.13, 600, 180, 0.9, 0.16),
                "ko": make(0.7, 260, 40, 0.35, 0.45),
                "round": make(0.22, 440, 440, 0.0, 0.18),
                "fight": make(0.35, 660, 880, 0.0, 0.22),
                "menu": make(0.05, 700, 700, 0.0, 0.12),
            }
            _MADE[key] = made
            self.sounds = {name: pygame.mixer.Sound(buffer=data) for name, data in made.items()}
        except (pygame.error, ValueError):
            logging.warning("Sound effects are unavailable", exc_info=True)

    def _callout_sound(self, key):
        """The callout's Sound, loaded (with its silence trimmed) only once
        per recording, so playing it costs nothing during a fight."""
        path = scenes.callout_path(key)
        if not path or not self.ok:
            return None
        try:
            stat = os.stat(path)
            stamp = (path, stat.st_size, stat.st_mtime_ns)
            cached = self.callouts.get(key)
            if not cached or cached[0] != stamp:
                self.callouts[key] = (stamp, voice.load_trimmed(path))
            return self.callouts[key][1]
        except (pygame.error, OSError):
            logging.warning("Could not load the callout %s", key, exc_info=True)
            return None

    def preload_callouts(self):
        for key in scenes.CALLOUTS:
            self._callout_sound(key)

    def callout(self, key):
        """Say a recorded pop-up line, if one has been recorded."""
        sound = self._callout_sound(key)
        if not sound:
            return False
        if self.voice:
            self.voice.stop()
        self.voice = sound
        sound.set_volume(self.options["sfx_volume"] / 10)
        sound.play()
        return True

    def sfx(self, name):
        if name in self.sounds:
            self.sounds[name].play()
