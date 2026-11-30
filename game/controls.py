"""Turns the keyboard into the input bit masks that the rules understand."""

import pygame

from . import settings, sim

BITS = {"left": sim.LEFT, "right": sim.RIGHT, "jump": sim.JUMP, "up": sim.UP,
        "down": sim.DOWN, "sprint": sim.SPRINT, "punch": sim.PUNCH, "kick": sim.KICK,
        "block": sim.BLOCK, "push": sim.PUSH, "grab": sim.GRAB}


def key_codes(bindings, player):
    """{key code: input bit} for one player's saved key names."""
    codes = {}
    for action, name in bindings[player].items():
        try:
            code = pygame.key.key_code(name)
        except ValueError:
            code = pygame.key.key_code(settings.DEFAULT_KEYS[player][action])
        codes[code] = codes.get(code, 0) | BITS[action]
    return codes


def read(codes, pressed, tapped):
    """pressed = pygame.key.get_pressed(); tapped = keys that went down this
    frame, so a very quick tap is not lost."""
    mask = 0
    for code, bit in codes.items():
        if code in tapped or pressed[code]:
            mask |= bit
    return mask
