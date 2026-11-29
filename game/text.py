"""Crisp pixel text with a dark drop shadow."""

import pygame

_fonts = {}


def render(text, size, color):
    if size not in _fonts:
        _fonts[size] = pygame.font.Font(None, size)
    return _fonts[size].render(text, False, color)


def draw(surface, text, pos, size=24, color=(250, 240, 220), anchor="center"):
    """anchor is any pygame.Rect attribute, e.g. center, topleft, topright."""
    image = render(text, size, color)
    rect = image.get_rect(**{anchor: pos})
    offset = 1 if size < 40 else 3
    surface.blit(render(text, size, (30, 16, 32)), rect.move(offset, offset))
    surface.blit(image, rect)
    return rect
