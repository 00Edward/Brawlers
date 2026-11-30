"""Placeholder fighters drawn in code: one flat colour each (pure black, pure
white), posed from a stick skeleton. To use real art later, replace frame()."""

import pygame

# Fighters 1-4. Black and white first; gold and blue join in bigger fights.
COLORS = ((0, 0, 0), (255, 255, 255), (236, 178, 36), (36, 84, 214))
FLASH_COLOR = (232, 36, 40)  # heavy hits
GRAVITY_COLOR = (176, 52, 255)  # gravity hits
CANVAS = (180, 140)
ORIGIN = (90, 126)  # where the centre of the feet sits on the canvas

# Joint positions relative to the feet, facing right (negative y is up).
# "f" limbs are on the front side, "b" limbs on the back side.
STAND = {
    "head": (2, -84), "neck": (0, -73), "hip": (-1, -45),
    "f_elbow": (13, -58), "f_hand": (21, -70),
    "b_elbow": (-8, -55), "b_hand": (9, -64),
    "f_knee": (10, -24), "f_foot": (14, -3),
    "b_knee": (-9, -24), "b_foot": (-14, -3),
}


def pose(**changes):
    joints = dict(STAND)
    joints.update(changes)
    return joints


def shifted(joints, dy):
    """Move the upper body down by dy pixels while the feet stay planted."""
    return {k: (x, y if k.endswith("foot") else y + (dy // 2 if k.endswith("knee") else dy))
            for k, (x, y) in joints.items()}


def _walk(front, back, bob):
    return shifted(pose(f_knee=front[0], f_foot=front[1], b_knee=back[0], b_foot=back[1]), bob)


def _run(front, back, f_arm, b_arm):
    return pose(head=(13, -80), neck=(9, -70), hip=(-1, -43),
                f_knee=front[0], f_foot=front[1], b_knee=back[0], b_foot=back[1],
                f_elbow=f_arm[0], f_hand=f_arm[1], b_elbow=b_arm[0], b_hand=b_arm[1])


_FORWARD_ARM = ((18, -56), (26, -68))
_BACK_ARM = ((-12, -60), (-20, -48))

WINDUP_PUNCH = pose(f_elbow=(-8, -62), f_hand=(6, -68), head=(-1, -84))
PUNCH = pose(head=(9, -82), neck=(6, -72), f_elbow=(26, -70), f_hand=(48, -69),
             b_elbow=(-10, -60), b_hand=(4, -64), f_knee=(16, -24), f_foot=(20, -3))
WINDUP_KICK = pose(head=(-3, -83), neck=(-3, -72), f_knee=(17, -50), f_foot=(9, -30),
                   b_knee=(-4, -23), b_foot=(-6, -3))
KICK = pose(head=(-16, -78), neck=(-13, -68), hip=(-3, -46), f_knee=(24, -45),
            f_foot=(53, -43), b_knee=(-6, -24), b_foot=(-8, -3),
            f_elbow=(-2, -56), f_hand=(10, -62), b_elbow=(-26, -60), b_hand=(-30, -46))

# A big spinning kick: coil, whip the leg up, full stretch high, follow through.
ROUNDHOUSE_COIL = pose(head=(-10, -78), neck=(-9, -68), hip=(-3, -40), f_knee=(14, -30),
                       f_foot=(6, -16), b_knee=(-12, -20), b_foot=(-10, -3),
                       f_elbow=(-22, -58), f_hand=(-34, -50), b_elbow=(8, -60), b_hand=(22, -68))
ROUNDHOUSE_TURN = pose(head=(-16, -80), neck=(-13, -71), f_knee=(18, -64), f_foot=(4, -46),
                       b_knee=(-3, -24), b_foot=(-5, -3), f_elbow=(-28, -70),
                       f_hand=(-42, -68), b_elbow=(6, -64), b_hand=(20, -74))
ROUNDHOUSE = pose(head=(-34, -60), neck=(-26, -55), hip=(-2, -50), f_knee=(30, -67),
                  f_foot=(61, -84), b_knee=(-4, -26), b_foot=(-9, -3),
                  f_elbow=(-20, -34), f_hand=(-10, -22), b_elbow=(-46, -64), b_hand=(-60, -74))
ROUNDHOUSE_THROUGH = pose(head=(-20, -72), neck=(-16, -64), hip=(-1, -46), f_knee=(26, -48),
                          f_foot=(47, -30), b_knee=(-5, -25), b_foot=(-8, -3),
                          f_elbow=(-30, -54), f_hand=(-44, -48), b_elbow=(-2, -50), b_hand=(14, -46))
JUMP_PUNCH_COIL = pose(head=(4, -82), neck=(1, -72), f_elbow=(-14, -76), f_hand=(-8, -96),
                       b_elbow=(14, -62), b_hand=(28, -68), f_knee=(15, -34), f_foot=(4, -20),
                       b_knee=(-12, -30), b_foot=(-26, -20))
JUMP_PUNCH = pose(head=(18, -76), neck=(13, -68), hip=(-3, -46), f_elbow=(30, -58),
                  f_hand=(48, -44), b_elbow=(-6, -76), b_hand=(-22, -86), f_knee=(9, -26),
                  f_foot=(-8, -18), b_knee=(-22, -36), b_foot=(-40, -26))
FLYING_KICK_COIL = pose(head=(-4, -78), neck=(-5, -68), f_knee=(19, -50), f_foot=(6, -30),
                        b_knee=(-2, -26), b_foot=(-18, -18), f_elbow=(10, -56),
                        f_hand=(20, -66), b_elbow=(-20, -62), b_hand=(-30, -70))
FLYING_KICK = pose(head=(-28, -66), neck=(-22, -59), hip=(-2, -40), f_knee=(27, -34),
                   f_foot=(55, -28), b_knee=(14, -20), b_foot=(-6, -16), f_elbow=(-8, -48),
                   f_hand=(6, -56), b_elbow=(-38, -50), b_hand=(-52, -42))

DUCK = pose(head=(6, -40), neck=(1, -31), hip=(-7, -18), f_knee=(15, -22), f_foot=(13, -3),
            b_knee=(-15, -12), b_foot=(-19, -3), f_elbow=(15, -20), f_hand=(21, -36),
            b_elbow=(-3, -17), b_hand=(11, -32))
SWEEP_WINDUP = pose(head=(-4, -46), neck=(-6, -37), hip=(-7, -20), f_knee=(14, -24),
                    f_foot=(8, -4), b_knee=(-17, -13), b_foot=(-20, -3),
                    f_elbow=(7, -26), f_hand=(17, -34), b_elbow=(-20, -24), b_hand=(-25, -8))
SWEEP = pose(head=(-22, -42), neck=(-18, -33), hip=(-7, -17), f_knee=(22, -11),
             f_foot=(52, -5), b_knee=(-2, -21), b_foot=(-17, -3),
             f_elbow=(-6, -23), f_hand=(6, -28), b_elbow=(-29, -19), b_hand=(-34, -4))

POSES = {
    "idle": (STAND, shifted(STAND, 1), shifted(STAND, 2), shifted(STAND, 1)),
    "walk": (_walk(((14, -24), (20, -3)), ((-12, -23), (-20, -3)), 1),
             _walk(((6, -24), (5, -3)), ((-1, -28), (-8, -12)), -1),
             _walk(((-6, -23), (-14, -3)), ((12, -25), (16, -3)), 1),
             _walk(((4, -28), (-3, -12)), ((-3, -24), (-4, -3)), -1)),
    "run": (_run(((19, -28), (28, -8)), ((-13, -24), (-31, -14)), _BACK_ARM, _FORWARD_ARM),
            _run(((7, -23), (1, -3)), ((0, -32), (-20, -26)), ((2, -55), (12, -54)), ((0, -55), (10, -58))),
            _run(((-13, -24), (-31, -14)), ((19, -28), (28, -8)), _FORWARD_ARM, _BACK_ARM),
            _run(((0, -32), (-20, -26)), ((7, -23), (1, -3)), ((0, -55), (10, -58)), ((2, -55), (12, -54)))),
    "dash": (pose(head=(22, -72), neck=(16, -64), hip=(0, -40), f_knee=(18, -28),
                  f_foot=(20, -7), b_knee=(-17, -25), b_foot=(-36, -14),
                  f_elbow=(25, -50), f_hand=(36, -58), b_elbow=(-2, -60), b_hand=(-18, -56)),),
    "jump": (pose(f_knee=(16, -38), f_foot=(8, -20), b_knee=(-4, -26), b_foot=(-16, -14),
                  f_elbow=(15, -68), f_hand=(22, -84), b_elbow=(-14, -66), b_hand=(-20, -80)),),
    "fall": (pose(f_knee=(13, -28), f_foot=(17, -8), b_knee=(-12, -28), b_foot=(-19, -9),
                  f_elbow=(18, -64), f_hand=(29, -72), b_elbow=(-17, -64), b_hand=(-28, -72)),),
    "punch": (WINDUP_PUNCH, PUNCH, STAND),
    "kick": (WINDUP_KICK, KICK, WINDUP_KICK),
    "roundhouse": (ROUNDHOUSE_COIL, ROUNDHOUSE_TURN, ROUNDHOUSE, ROUNDHOUSE_THROUGH,
                   WINDUP_KICK),
    "jump_punch": (JUMP_PUNCH_COIL, JUMP_PUNCH),
    "flying_kick": (FLYING_KICK_COIL, FLYING_KICK),
    "duck": (DUCK,),
    "sweep": (SWEEP_WINDUP, SWEEP, SWEEP_WINDUP),
    "block": (pose(head=(-3, -82), neck=(-4, -72), f_elbow=(14, -57), f_hand=(15, -82),
                   b_elbow=(7, -54), b_hand=(10, -74)),),
    "hit": (pose(head=(-17, -80), neck=(-11, -71), hip=(0, -45), f_elbow=(4, -58),
                 f_hand=(17, -55), b_elbow=(-24, -60), b_hand=(-32, -68)),),
    "ko": (pose(head=(-24, -50), neck=(-15, -44), hip=(6, -32), f_elbow=(-8, -28),
                f_hand=(-2, -14), b_elbow=(-30, -36), b_hand=(-40, -24),
                f_knee=(26, -36), f_foot=(40, -22), b_knee=(20, -22), b_foot=(32, -8)),
           pose(head=(-42, -9), neck=(-30, -8), hip=(2, -8), f_elbow=(-18, -3),
                f_hand=(-4, -4), b_elbow=(-32, -18), b_hand=(-20, -22),
                f_knee=(21, -17), f_foot=(38, -4), b_knee=(24, -6), b_foot=(46, -4))),
    "victory": (pose(f_elbow=(15, -82), f_hand=(19, -104), b_elbow=(-15, -58), b_hand=(-3, -48),
                     head=(0, -85)),
                pose(f_elbow=(13, -84), f_hand=(13, -108), b_elbow=(-15, -58), b_hand=(-3, -48),
                     head=(0, -85))),
}
# A knockdown looks like the start of a KO; then the fighter crouches to get up.
POSES["down"] = POSES["ko"]
POSES["land"] = (DUCK,)
# High guard: both forearms crossed above the head.
POSES["guard_up"] = (pose(head=(0, -80), neck=(0, -71), f_elbow=(14, -86), f_hand=(-4, -104),
                          b_elbow=(-12, -86), b_hand=(8, -104)),)
POSES["uppercut"] = (
    pose(head=(2, -70), neck=(0, -61), hip=(-3, -36), f_knee=(14, -20), f_foot=(16, -3),
         b_knee=(-12, -18), b_foot=(-16, -3), f_elbow=(10, -36), f_hand=(18, -46),
         b_elbow=(-10, -52), b_hand=(4, -60)),
    pose(head=(6, -88), neck=(4, -78), hip=(0, -48), f_elbow=(22, -86), f_hand=(30, -108),
         b_elbow=(-12, -62), b_hand=(-4, -52), f_knee=(12, -26), f_foot=(16, -3)),
    STAND)
POSES["push"] = (
    pose(f_elbow=(6, -62), f_hand=(10, -66), b_elbow=(2, -56), b_hand=(8, -58)),
    pose(head=(6, -83), neck=(4, -73), f_elbow=(22, -66), f_hand=(38, -66),
         b_elbow=(20, -56), b_hand=(36, -54), f_knee=(14, -24), f_foot=(20, -3)),
    STAND)
# Dive bomb: tuck, then a tight cannonball.
POSES["dive_bomb"] = (
    pose(head=(6, -78), neck=(3, -68), hip=(-2, -46), f_knee=(14, -54), f_foot=(4, -40),
         b_knee=(-8, -52), b_foot=(-14, -38), f_elbow=(14, -60), f_hand=(16, -48),
         b_elbow=(-12, -62), b_hand=(-14, -50)),
    pose(head=(8, -62), neck=(4, -54), hip=(-4, -38), f_knee=(14, -48), f_foot=(6, -32),
         b_knee=(-12, -46), b_foot=(-6, -30), f_elbow=(16, -46), f_hand=(10, -36),
         b_elbow=(-14, -48), b_hand=(-4, -36)))
POSES["stagger"] = (pose(head=(-12, -80), neck=(-8, -71), hip=(2, -44), f_elbow=(14, -54),
                         f_hand=(26, -44), b_elbow=(-26, -62), b_hand=(-36, -54),
                         f_knee=(12, -22), f_foot=(20, -3), b_knee=(-8, -24), b_foot=(-18, -3)),)
POSES["grab"] = (pose(head=(8, -82), neck=(5, -72), f_elbow=(24, -64), f_hand=(40, -62),
                      b_elbow=(20, -56), b_hand=(36, -54), f_knee=(16, -24), f_foot=(22, -3)),)
POSES["holding"] = (pose(head=(4, -83), neck=(2, -73), f_elbow=(20, -62), f_hand=(30, -66),
                         b_elbow=(18, -54), b_hand=(30, -56)),)
POSES["held"] = (pose(head=(-8, -82), neck=(-5, -72), f_elbow=(10, -66), f_hand=(4, -78),
                      b_elbow=(-18, -60), b_hand=(-26, -70), f_knee=(8, -22), f_foot=(12, -3),
                      b_knee=(-12, -24), b_foot=(-20, -3)),)
POSES["throw"] = (pose(head=(-8, -80), neck=(-6, -70), f_elbow=(-20, -78), f_hand=(-34, -88),
                       b_elbow=(-18, -66), b_hand=(-30, -74), f_knee=(14, -24), f_foot=(22, -3),
                       b_knee=(-10, -22), b_foot=(-20, -3)),)
POSES["getup"] = (SWEEP_WINDUP, DUCK)


def _limb(surface, color, points, width):
    """A thick line through the points with rounded joints."""
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        steps = max(1, int(max(abs(x2 - x1), abs(y2 - y1))))
        for i in range(steps + 1):
            t = i / steps
            pygame.draw.circle(surface, color, (round(x1 + (x2 - x1) * t),
                                                round(y1 + (y2 - y1) * t)), width // 2)


def draw_pose(joints, color):
    surface = pygame.Surface(CANVAS, pygame.SRCALPHA)
    p = {k: (x + ORIGIN[0], y + ORIGIN[1]) for k, (x, y) in joints.items()}
    neck, hip = p["neck"], p["hip"]
    shoulder = (neck[0], neck[1] + 3)
    _limb(surface, color, (shoulder, p["b_elbow"], p["b_hand"]), 8)
    _limb(surface, color, (hip, p["b_knee"], p["b_foot"]), 10)
    pygame.draw.polygon(surface, color, (
        (neck[0] - 11, neck[1] + 1), (neck[0] + 11, neck[1] + 1),
        (hip[0] + 8, hip[1] + 2), (hip[0] - 8, hip[1] + 2)))
    pygame.draw.circle(surface, color, hip, 8)
    _limb(surface, color, (neck, p["head"]), 8)
    pygame.draw.circle(surface, color, p["head"], 10)
    _limb(surface, color, (hip, p["f_knee"], p["f_foot"]), 10)
    _limb(surface, color, (shoulder, p["f_elbow"], p["f_hand"]), 8)
    for name in ("f_hand", "b_hand"):
        pygame.draw.circle(surface, color, p[name], 6)
    for name in ("f_foot", "b_foot"):
        x, y = p[name]
        pygame.draw.ellipse(surface, color, (x - 4, y - 4, 14, 8))
    return surface


def frame_index(state, timer, attack=None):
    """Which pose of a state to show. attack is the ATTACKS entry for attacks."""
    if state == "idle":
        return timer // 12 % 4
    if state == "walk":
        return timer // 8 % 4
    if state == "run":
        return timer // 5 % 4
    if state == "victory":
        return timer // 20 % 2
    if state == "ko":
        return 0 if timer < 24 else 1
    if state == "down":
        return 0 if timer < 10 else 1
    if state == "getup":
        return 0 if timer < 9 else 1
    if state == "roundhouse":
        hold = attack["startup"] + attack["active"] + 3
        if timer < 2:
            return 0
        if timer < attack["startup"] - 1:
            return 1
        return 2 if timer < hold else 3 if timer < hold + 7 else 4
    if attack and "active" not in attack:  # leaping attacks
        return 0 if timer < attack["startup"] else 1
    if attack:
        if timer < attack["startup"]:
            return 0
        # Hold the extended limb a few frames past the active window.
        return 1 if timer < attack["startup"] + attack["active"] + 4 else 2
    return 0


_BASE = None  # every pose in white, drawn once; colours are tinted from it


def _base_frames():
    global _BASE
    if _BASE is None:
        right = {name: [draw_pose(j, (255, 255, 255)) for j in poses]
                 for name, poses in POSES.items()}
        left = {name: [pygame.transform.flip(s, True, False) for s in frames]
                for name, frames in right.items()}
        _BASE = {1: right, -1: left}
    return _BASE


class SpriteSet:
    """The fighters' frames in any colour, made when first needed."""

    def __init__(self):
        self.base = _base_frames()
        self.tinted = {}

    def frames_for(self, color):
        color = tuple(color)
        if color not in self.tinted:
            tinted = {}
            for facing, states in self.base.items():
                tinted[facing] = {}
                for name, frames in states.items():
                    copies = []
                    for frame in frames:
                        copy = frame.copy()
                        copy.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
                        copies.append(copy)
                    tinted[facing][name] = copies
            self.tinted[color] = tinted
        return self.tinted[color]

    def draw(self, target, player, state, facing, index, x, y, flash=None, color=None):
        """flash: None, "heavy" or "gravity" to draw in a flash colour.
        color: the fighter's own colour; by default the one for their place."""
        if state == "blockstun":
            state = "block"
        if flash:
            color = FLASH_COLOR if flash == "heavy" else GRAVITY_COLOR
        elif color is None:
            color = COLORS[player % len(COLORS)]
        frames = self.frames_for(color)[facing][state]
        image = frames[index % len(frames)]
        left = ORIGIN[0] if facing == 1 else CANVAS[0] - ORIGIN[0]
        target.blit(image, (round(x) - left, round(y) - ORIGIN[1] + 1))
