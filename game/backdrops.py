"""Photo backdrops from the backdrops folder: a random one for every fight.

Each picture is used twice: at full strength on the loading screen, and toned
down to the middle of the brightness range as the stage background, so that
both the black and the white fighter stay easy to see. Any JPG or PNG put in
the folder joins the rotation. With none there (or one that will not load),
the stage falls back to its code-drawn theme."""

import logging
import os
import random
import zlib

import pygame

from . import config as C

EXTENSIONS = (".jpg", ".jpeg", ".png")
# The stage version is squeezed into this brightness range (0-255).
STAGE_LOW, STAGE_HIGH = 72, 184

_rng = random.Random()  # separate, so the fight's own randomness is untouched
_bag = []               # names still to come before any repeats
_last = None
_art = {}               # name -> full-strength picture, or None if it failed
_stage = {}             # name -> (toned picture, floor, edge, body, shade)


def names(folder=None):
    folder = folder or C.BACKDROPS_DIR
    try:
        files = os.listdir(folder)
    except OSError:
        return []
    return sorted(f for f in files if f.lower().endswith(EXTENSIONS)
                  and os.path.isfile(os.path.join(folder, f)))


def pick(folder=None):
    """The next backdrop name, or None. Every picture is shown once before any
    comes round again, and the same one is never used twice in a row."""
    global _bag, _last
    available = names(folder)
    if not available:
        return None
    _bag = [n for n in _bag if n in available]
    if not _bag:
        _bag = available[:]
        _rng.shuffle(_bag)
        if len(_bag) > 1 and _bag[-1] == _last:
            _bag[0], _bag[-1] = _bag[-1], _bag[0]
    _last = _bag.pop()
    return _last


def _cover(image, size):
    """Scale to fill size, cropping the overflow from the middle."""
    scale = max(size[0] / image.get_width(), size[1] / image.get_height())
    scaled = pygame.transform.smoothscale(
        image, (max(size[0], round(image.get_width() * scale)),
                max(size[1], round(image.get_height() * scale))))
    rect = pygame.Rect((0, 0), size)
    rect.center = scaled.get_rect().center
    return scaled.subsurface(rect).copy()


def art(name, folder=None):
    """The full-strength 640x360 picture, or None."""
    if not name:
        return None
    if name not in _art:
        _art[name] = None
        try:
            image = pygame.image.load(os.path.join(folder or C.BACKDROPS_DIR, name))
            _art[name] = _cover(image.convert() if pygame.display.get_surface() else image,
                                (C.WIDTH, C.HEIGHT))
        except (pygame.error, OSError, ValueError):
            logging.warning("Could not load backdrop %s", name, exc_info=True)
    return _art[name]


def _luma(color):
    return 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def stage(name, folder=None):
    """(toned picture, floor, floor edge, platform body, dark shade), or None."""
    if not name:
        return None
    if name in _stage:
        return _stage[name]
    picture = art(name, folder)
    if picture is None:
        return None
    small = pygame.transform.smoothscale(picture, (64, 36))
    pixels = sorted((tuple(small.get_at((x, y)))[:3] for y in range(36) for x in range(64)),
                    key=_luma)
    count = len(pixels)
    low, high = _luma(pixels[count // 50]), _luma(pixels[-count // 50 - 1])
    # out = picture * gain + offset, mapping low..high onto STAGE_LOW..STAGE_HIGH
    gain = min(1.0, (STAGE_HIGH - STAGE_LOW) / max(40.0, high - low))
    offset = round(STAGE_LOW - gain * low)

    def tone(color):
        return tuple(max(0, min(255, round(c * gain + offset))) for c in color)

    toned = picture.copy()
    level = round(gain * 255)
    toned.fill((level, level, level), special_flags=pygame.BLEND_RGB_MULT)
    if offset > 0:
        toned.fill((offset,) * 3, special_flags=pygame.BLEND_RGB_ADD)
    elif offset < 0:
        toned.fill((-offset,) * 3, special_flags=pygame.BLEND_RGB_SUB)
    # The few pixels beyond the measured range: hold them in it too.
    toned.fill((STAGE_LOW - 8,) * 3, special_flags=pygame.BLEND_RGB_MAX)
    toned.fill((STAGE_HIGH + 8,) * 3, special_flags=pygame.BLEND_RGB_MIN)

    def average(group):
        return tuple(sum(p[i] for p in group) // len(group) for i in range(3))

    dark = tone(average(pixels[:count // 4]))
    light = tone(average(pixels[-count // 4:]))
    floor = _mix(dark, light, 0.15)
    edge = light
    body = _mix(dark, light, 0.3)
    shade = _mix(dark, (0, 0, 0), 0.5)
    _stage[name] = (toned, floor, edge, body, shade)
    return _stage[name]


def tone_range(surface, rect):
    """Darkest and brightest brightness inside rect (used by the tests)."""
    values = [_luma(surface.get_at((x, y))) for y in range(rect.top, rect.bottom, 4)
              for x in range(rect.left, rect.right, 4)]
    return min(values), max(values)


TIPS = (
    "Punch, punch, kick turns the kick into an 18 damage roundhouse.",
    "Duck to let punches and roundhouses pass over you.",
    "Sweep with duck + kick to knock your opponent off their feet.",
    "Sprint and hold Punch or Kick for a leaping attack.",
    "The farther away a leap starts, the harder it hits.",
    "Leap from a platform onto someone below for a GRAVITY hit.",
    "Press Down mid-leap to dive at a steep angle.",
    "Blocking stops all damage, but only on the ground.",
    "Double-tap left or right to dash. You get two.",
    "Double-tap Down to drop through a platform.",
    "Tap Block just before a hit to parry. Three in a row is a counter.",
    "Up + Punch is an uppercut. Follow it with a dive bomb: Down + Punch in the air.",
    "Hold Up to guard against dive bombs from above.",
    "Grabbed? Mash Push to break free and shove them away.",
)


def tip(name):
    """A tip that is the same on both PCs for the same backdrop."""
    return TIPS[zlib.crc32((name or "").encode("utf-8")) % len(TIPS)]


def title(name):
    """'cape_sounion.jpg' -> 'CAPE SOUNION'."""
    if not name:
        return ""
    return os.path.splitext(name)[0].replace("_", " ").replace("-", " ").upper()
