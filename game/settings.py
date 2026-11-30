"""Player settings, saved to settings.json. A missing or damaged file, or a bad
value in it, falls back to the default instead of stopping the game."""

import copy
import json
import logging
import os

from . import config as C

ACTIONS = ("left", "right", "jump", "up", "down", "sprint", "punch", "kick", "block",
           "push", "grab")

DEFAULT_KEYS = (
    {"left": "a", "right": "d", "jump": "space", "up": "w", "down": "s",
     "sprint": "left shift", "punch": "p", "kick": "k", "block": "left alt",
     "push": "j", "grab": "i"},
    {"left": "left", "right": "right", "jump": "right shift", "up": "up", "down": "down",
     "sprint": "right ctrl", "punch": ",", "kick": ".", "block": "/",
     "push": ";", "grab": "'"},
)

# Earlier versions' defaults. A save that still holds exactly one of these was
# never customised, so it moves to the current defaults.
_OLD_P2 = {"left": "left", "right": "right", "up": "up", "down": "down",
           "sprint": "right ctrl"}
_OLD_P1 = {"left": "a", "right": "d", "up": "w", "down": "s", "sprint": "left shift"}
OLD_DEFAULT_KEYS = (
    [dict(_OLD_P1, punch="f", kick="g", block="h"),
     dict(_OLD_P2, punch="j", kick="k", block="l")],
    [dict(_OLD_P1, punch="p", kick="k", block="left alt"),
     dict(_OLD_P2, punch=",", kick=".", block="/")],
    [dict(_OLD_P1, punch="g", kick="v", block="left alt"),
     dict(_OLD_P2, punch=",", kick=".", block="/")],
)

DEFAULTS = {
    "fullscreen": True,
    "music_on": True,
    "music_volume": 7,      # 0-10
    "sfx_volume": 7,        # 0-10
    "shuffle": False,
    "rounds_to_win": 2,     # 1-3
    "round_seconds": 99,    # 0 (no limit), 60 or 99
    "last_ip": "",
    "opening_track": "Ready 4 War.mp3",  # plays first when the game opens; "" for none
    "muted": False,
    "repeat": "all",  # all, one or off
    "fighter_color": "",  # "#RRGGBB" for your fighter, or "" for the usual black
    "fighter_color_2": "",  # CPU 1 (right-hand box, Dojo), or "" for white
    "fighter_color_3": "",  # CPU 2, or "" for gold
    "fighter_color_4": "",  # CPU 3, or "" for blue
    "cpus": 1,              # CPUs in the right-hand box and the Dojo: 0 to 3  # music file that always plays first when the game opens
    "practice_scene": "scene_1",  # dialogue played before Practice; "" for none
    "keys": DEFAULT_KEYS,
}


def defaults():
    data = copy.deepcopy(DEFAULTS)
    data["keys"] = [dict(k) for k in DEFAULT_KEYS]
    return data


def load(path=C.SETTINGS_FILE):
    data = defaults()
    try:
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
        if not isinstance(saved, dict):
            raise ValueError("settings file is not an object")
    except FileNotFoundError:
        return data
    except (OSError, ValueError):
        logging.warning("Could not read settings; using defaults", exc_info=True)
        return data

    for key in ("fullscreen", "music_on", "shuffle", "muted"):
        if isinstance(saved.get(key), bool):
            data[key] = saved[key]
    ranges = {"music_volume": range(11), "sfx_volume": range(11),
              "rounds_to_win": (1, 2, 3), "round_seconds": (0, 60, 99)}
    for key, allowed in ranges.items():
        if type(saved.get(key)) is int and saved[key] in allowed:
            data[key] = saved[key]
    if isinstance(saved.get("practice_scene"), str):
        data["practice_scene"] = saved["practice_scene"][:64]
    from . import colors
    if saved.get("cpus") in (0, 1, 2, 3):
        data["cpus"] = saved["cpus"]
    for key in ("fighter_color", "fighter_color_2", "fighter_color_3", "fighter_color_4"):
        if isinstance(saved.get(key), str):
            data[key] = colors.clean(saved[key])
    if isinstance(saved.get("opening_track"), str):
        data["opening_track"] = os.path.basename(saved["opening_track"])[:200]
    if saved.get("repeat") in ("all", "one", "off"):
        data["repeat"] = saved["repeat"]
    if isinstance(saved.get("last_ip"), str):
        data["last_ip"] = saved["last_ip"][:64]
    keys = saved.get("keys")
    if isinstance(keys, list) and len(keys) == 2 and keys not in OLD_DEFAULT_KEYS:
        for player, chosen in enumerate(keys):
            if not isinstance(chosen, dict):
                continue
            for action in ACTIONS:
                if isinstance(chosen.get(action), str):
                    data["keys"][player][action] = chosen[action]
    return data


def save(data, path=C.SETTINGS_FILE):
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
    except OSError:
        logging.warning("Could not save settings", exc_info=True)
