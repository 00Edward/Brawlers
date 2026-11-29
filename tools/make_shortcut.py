"""Create (or refresh) the "Mono Brawl" desktop shortcut and its icon.

    python tools/make_shortcut.py

Run it again if you move the game folder or reinstall Python.
"""

import io
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame  # noqa: E402

from game import sprites  # noqa: E402

ICON = os.path.join(ROOT, "icon.ico")


def make_icon(path=ICON):
    """The two fighters' heads and fists, saved as a 256x256 .ico."""
    art = pygame.Surface((96, 96))
    art.fill((188, 108, 116))
    for player, facing, x in ((0, 1, 24), (1, -1, 72)):
        figure = sprites.draw_pose(sprites.STAND, sprites.COLORS[player])
        if facing == -1:
            figure = pygame.transform.flip(figure, True, False)
        head_x = sprites.ORIGIN[0] + 2
        if facing == -1:
            head_x = sprites.CANVAS[0] - head_x
        art.blit(figure, (x - head_x, 24 - (sprites.ORIGIN[1] - 84)))
    png = io.BytesIO()
    pygame.image.save(pygame.transform.scale(art, (256, 256)), png, "icon.png")
    data = png.getvalue()
    with open(path, "wb") as handle:
        # ICO header, one entry (0 means 256 pixels), then the PNG itself.
        handle.write(struct.pack("<HHH", 0, 1, 1))
        handle.write(struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(data), 22))
        handle.write(data)


SCRIPT = """
$desktop = [Environment]::GetFolderPath('Desktop')
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Mono Brawl.lnk'))
$link.TargetPath = $env:MB_PYTHON
$link.Arguments = '"' + (Join-Path $env:MB_ROOT 'main.py') + '"'
$link.WorkingDirectory = $env:MB_ROOT
$link.IconLocation = $env:MB_ICON + ',0'
$link.Description = 'Mono Brawl - two player fighting game'
$link.Save()
$link.FullName
"""


def make_shortcut():
    # pythonw.exe starts the game without a console window.
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    env = dict(os.environ, MB_PYTHON=pythonw, MB_ROOT=ROOT, MB_ICON=ICON)
    subprocess.run(["powershell", "-NoProfile", "-Command", SCRIPT], env=env, check=True)


if __name__ == "__main__":
    make_icon()
    make_shortcut()
