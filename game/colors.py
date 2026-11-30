"""Fighter colours chosen by the players, written as "#RRGGBB"."""

import re

_HEX = re.compile(r"#?([0-9a-fA-F]{6})")

# Quick choices for the colour picker.
PRESETS = (
    ("BLACK", (0, 0, 0)), ("WHITE", (255, 255, 255)), ("GOLD", (236, 178, 36)),
    ("BLUE", (36, 84, 214)), ("RED", (210, 40, 48)), ("GREEN", (40, 170, 72)),
    ("PURPLE", (130, 60, 200)), ("ORANGE", (240, 120, 30)), ("PINK", (240, 110, 170)),
    ("TEAL", (30, 160, 160)), ("BROWN", (120, 74, 40)), ("GREY", (128, 128, 128)),
    ("NAVY", (24, 32, 90)), ("LIME", (170, 230, 40)), ("CRIMSON", (140, 10, 30)),
    ("SKY", (120, 190, 250)),
)


def parse(value):
    """(r, g, b) from "#RRGGBB" or "RRGGBB", or None if it is not one."""
    if not isinstance(value, str):
        return None
    match = _HEX.fullmatch(value.strip())
    if not match:
        return None
    digits = match.group(1)
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))


def to_hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def clean(value):
    """A tidy "#RRGGBB", or "" when there is no valid colour."""
    rgb = parse(value)
    return to_hex(rgb) if rgb else ""
