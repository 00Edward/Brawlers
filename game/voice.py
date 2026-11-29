"""Recording a line from the microphone, and measuring how loud a clip is.

The microphone is only open between start() and stop()/cancel().
"""

import array
import logging
import math
import time
import wave

import pygame

from . import config as C
from .scenes import SceneError

RATE = 44100
SILENCE = 300  # loudest sample (of 32767) below which nothing was heard
QUIET_SHARE = 0.05  # quieter than this share of the loudest moment is silence
PRE_ROLL = 0.03     # seconds kept before the first sound
TAIL = 0.12         # ...and after the last


def open_microphone(callback):
    """Start capturing 16-bit mono from the default microphone. Returns an
    object with close(). callback receives bytes."""
    try:
        from pygame._sdl2 import AudioDevice, get_audio_device_names
        from pygame._sdl2.audio import AUDIO_S16
        names = get_audio_device_names(True)
        if not names:
            raise SceneError("No microphone was found")
        device = AudioDevice(devicename=None, iscapture=True, frequency=RATE,
                             audioformat=AUDIO_S16, numchannels=1, chunksize=1024,
                             allowed_changes=0,
                             callback=lambda _, data: callback(bytes(data)))
        device.pause(0)
    except (ImportError, pygame.error, OSError, TypeError):
        logging.warning("Could not open the microphone", exc_info=True)
        raise SceneError("The microphone could not be opened") from None
    return device


def peak(data):
    samples = array.array("h", data[:len(data) // 2 * 2])
    return max(map(abs, samples), default=0)


def silence_bounds(samples, rate, channels=1):
    """(first, last) sample frame worth keeping: the silence before someone
    starts talking, and after they stop, is left out."""
    frames = len(samples) // channels
    mono = samples[::channels] if channels > 1 else samples
    loudest = max(map(abs, mono), default=0)
    if loudest < SILENCE:
        return 0, frames
    threshold = max(SILENCE, loudest * QUIET_SHARE)
    first = next(i for i, v in enumerate(mono) if abs(v) > threshold)
    last = frames - next(i for i, v in enumerate(reversed(mono)) if abs(v) > threshold)
    return max(0, first - int(PRE_ROLL * rate)), min(frames, last + int(TAIL * rate))


def load_trimmed(path):
    """A pygame Sound of the clip that starts the instant the voice does."""
    sound = pygame.mixer.Sound(path)
    mixer = pygame.mixer.get_init()
    if not mixer or mixer[1] != -16:
        return sound
    rate, _, channels = mixer
    samples = array.array("h", sound.get_raw())
    first, last = silence_bounds(samples, rate, channels)
    if (first, last) == (0, len(samples) // channels):
        return sound
    return pygame.mixer.Sound(buffer=samples[first * channels:last * channels].tobytes())


class Recorder:
    def __init__(self, opener=None, limit=C.MAX_LINE_SECONDS):
        self.LIMIT = limit - 0.1  # stay safely under the limit
        self.chunks = []
        self.size = 0
        self.level = 0.0  # 0-1, for the meter
        self.device = (opener or open_microphone)(self._receive)
        self.started = time.monotonic()

    def _receive(self, data):  # called from the audio thread
        room = int(self.LIMIT * RATE) * 2 - self.size
        data = data[:max(0, room)]
        if data:
            self.chunks.append(data)
            self.size += len(data)
            self.level = min(1.0, math.sqrt(peak(data) / 32767))

    @property
    def seconds(self):
        return self.size / 2 / RATE

    @property
    def full(self):
        # The clock is a backstop in case the device delivers nothing.
        return self.seconds >= self.LIMIT - 0.01 or time.monotonic() - self.started > self.LIMIT + 1

    def cancel(self):
        if self.device:
            self.device.close()
            self.device = None

    def stop(self, path, trim=0.0):
        """Close the microphone and save a WAV. trim cuts seconds off the end
        (the click of the key that stopped the recording)."""
        self.cancel()
        data = b"".join(self.chunks)
        cut = int(trim * RATE) * 2
        if cut and len(data) > cut * 3:
            data = data[:-cut]
        if len(data) < RATE // 2 or peak(data) < SILENCE:
            raise SceneError("Nothing was heard. Check the microphone and Windows "
                             "privacy settings")
        # Start the clip right where the voice starts, so it plays without delay.
        samples = array.array("h", data)
        first, last = silence_bounds(samples, RATE)
        data = samples[first:last].tobytes()
        try:
            with wave.open(path, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(RATE)
                out.writeframes(data)
        except (OSError, wave.Error):
            logging.warning("Could not save the recording", exc_info=True)
            raise SceneError("The recording could not be saved") from None


def loudness(sound, per_second=C.FPS):
    """The volume of a pygame Sound over time, 0-1, one value per frame. Used to
    make the speaker move as they talk."""
    mixer = pygame.mixer.get_init()
    if not mixer or mixer[1] != -16:
        return []
    rate, _, channels = mixer
    samples = array.array("h", sound.get_raw())
    step = max(1, rate // per_second) * channels
    levels = [peak(samples[i:i + step:4].tobytes()) for i in range(0, len(samples), step)]
    loudest = max(levels, default=0)
    return [v / loudest for v in levels] if loudest else []
