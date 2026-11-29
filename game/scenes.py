"""The library of voiced dialogue scenes.

Each scene is a folder in scenes/ holding scene.json and its voice clips:

    {"version": 1, "name": "Scene 1",
     "lines": [{"speaker": 0, "audio": "black.wav"},
               {"speaker": 1, "audio": "white.wav"}]}

speaker 0 is BLACK and 1 is WHITE. Lines play in the order listed. For now each
speaker has at most one line, shorter than 8 seconds.
"""

import json
import logging
import os
import shutil
import wave

import pygame

from . import config as C

CLIP_TYPES = (".wav", ".mp3", ".ogg", ".flac")
SPEAKER_FILES = ("black", "white")
MAX_NAME = 24
MAX_CLIP_BYTES = 20 * 1024 * 1024
# Pop-ups that can be given a recorded voice line
CALLOUTS = {"gravity_punch": "GRAVITY PUNCH", "gravity_kick": "GRAVITY KICK"}


class SceneError(Exception):
    """Something the player should be told about, in plain words."""


def clip_seconds(path):
    """How long an audio file is. Raises SceneError if it cannot be played."""
    try:
        if os.path.getsize(path) > MAX_CLIP_BYTES:
            raise SceneError("That file is too big for one short line")
        if pygame.mixer.get_init():
            return pygame.mixer.Sound(path).get_length()
        with wave.open(path) as clip:  # no sound device: WAV only
            return clip.getnframes() / clip.getframerate()
    except (pygame.error, wave.Error, OSError, EOFError, ZeroDivisionError):
        raise SceneError("That file could not be read as audio") from None


def store_clip(folder, stem, source, limit):
    """Copy an audio file to folder/stem.ext, replacing any older take.
    Returns the new file name."""
    extension = os.path.splitext(source)[1].lower()
    if extension not in CLIP_TYPES:
        raise SceneError("Use a WAV, MP3, OGG or FLAC file")
    seconds = clip_seconds(source)
    if seconds >= limit:
        raise SceneError(f"That is {seconds:.1f}s. It must be under {limit:g} seconds")
    filename = stem + extension
    target = os.path.join(folder, filename)
    try:
        os.makedirs(folder, exist_ok=True)
        if os.path.abspath(source) != os.path.abspath(target):
            shutil.copyfile(source, target + ".tmp")
            os.replace(target + ".tmp", target)
    except OSError:
        logging.warning("Could not store a voice clip", exc_info=True)
        raise SceneError("The clip could not be saved") from None
    remove_clips(folder, stem, keep=filename)
    return filename


def remove_clips(folder, stem, keep=None):
    for extension in CLIP_TYPES:
        filename = stem + extension
        if filename != keep:
            try:
                os.remove(os.path.join(folder, filename))
            except FileNotFoundError:
                pass
            except OSError:
                logging.warning("Could not remove %s", filename, exc_info=True)


def callout_path(key):
    """The recorded line for a callout, or None."""
    for extension in CLIP_TYPES:
        path = os.path.join(C.CALLOUTS_DIR, key + extension)
        if os.path.isfile(path):
            return path
    return None


def set_callout(key, source):
    store_clip(C.CALLOUTS_DIR, key, source, C.MAX_CALLOUT_SECONDS)


def clear_callout(key):
    remove_clips(C.CALLOUTS_DIR, key)


def clean_name(name):
    return "".join(c for c in str(name) if c.isprintable()).strip()[:MAX_NAME]


class Scene:
    def __init__(self, folder, name, lines=None):
        self.folder = folder
        self.id = os.path.basename(folder)
        self.name = name
        self.lines = lines or []  # [{"speaker": 0, "audio": "black.wav"}]

    def clip(self, speaker):
        """Full path of a speaker's voice clip, or None."""
        for line in self.lines:
            if line["speaker"] == speaker:
                path = os.path.join(self.folder, line["audio"])
                return path if os.path.isfile(path) else None
        return None

    def save(self):
        os.makedirs(self.folder, exist_ok=True)
        target = os.path.join(self.folder, "scene.json")
        with open(target + ".tmp", "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "name": self.name, "lines": self.lines}, handle, indent=2)
        os.replace(target + ".tmp", target)

    def rename(self, name):
        name = clean_name(name)
        if name:
            self.name = name
            self.save()

    # ------------------------------------------------------------- clips
    def set_clip(self, speaker, source):
        """Copy an audio file in as this speaker's line, replacing any old one."""
        filename = store_clip(self.folder, SPEAKER_FILES[speaker], source,
                              C.MAX_LINE_SECONDS)
        others = [line for line in self.lines if line["speaker"] != speaker]
        self.lines = sorted(others + [{"speaker": speaker, "audio": filename}],
                            key=lambda line: line["speaker"])
        self.save()

    def clear_clip(self, speaker):
        self._remove_files(speaker)
        self.lines = [line for line in self.lines if line["speaker"] != speaker]
        self.save()

    def _remove_files(self, speaker):
        remove_clips(self.folder, SPEAKER_FILES[speaker])


class Library:
    def __init__(self, folder=None):
        self.folder = folder or C.SCENES_DIR
        if not os.path.isdir(self.folder):  # first run: give them one to fill
            try:
                self.create()
            except OSError:
                logging.warning("Could not create the scenes folder", exc_info=True)

    def load(self, scene_id):
        """The scene with this id, or None if it is missing or damaged."""
        if not scene_id or os.path.basename(scene_id) != scene_id or scene_id in (".", ".."):
            return None
        folder = os.path.join(self.folder, scene_id)
        try:
            with open(os.path.join(folder, "scene.json"), encoding="utf-8") as handle:
                data = json.load(handle)
            name = clean_name(data["name"]) or scene_id
            lines, seen = [], set()
            for line in data["lines"]:
                speaker, audio = line["speaker"], line["audio"]
                # Only our own two file names: a shared scene folder cannot
                # point at files elsewhere on the computer.
                stem, extension = os.path.splitext(audio)
                if speaker in (0, 1) and speaker not in seen \
                        and stem == SPEAKER_FILES[speaker] and extension in CLIP_TYPES:
                    seen.add(speaker)
                    lines.append({"speaker": speaker, "audio": audio})
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            logging.warning("Skipping a damaged scene: %s", scene_id, exc_info=True)
            return None
        return Scene(folder, name, lines)

    def all(self):
        try:
            names = os.listdir(self.folder)
        except OSError:
            return []
        # scene_2 before scene_10
        names.sort(key=lambda n: (len(n), n))
        return [scene for scene in map(self.load, names) if scene]

    def create(self):
        number = 1
        while os.path.exists(os.path.join(self.folder, f"scene_{number}")):
            number += 1
        scene = Scene(os.path.join(self.folder, f"scene_{number}"), f"Scene {number}")
        scene.save()
        return scene

    def delete(self, scene):
        """Remove a scene's own files. Anything else in its folder is kept."""
        for speaker in (0, 1):
            scene._remove_files(speaker)
        try:
            os.remove(os.path.join(scene.folder, "scene.json"))
            os.rmdir(scene.folder)
        except OSError:
            logging.warning("Could not fully delete %s", scene.id, exc_info=True)
