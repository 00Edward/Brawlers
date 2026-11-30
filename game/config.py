"""Fixed numbers for the whole game. Distances are pixels on the 640x360 canvas,
times are frames at 60 frames per second."""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC_DIR = os.path.join(ROOT, "music")
SETTINGS_FILE = os.path.join(ROOT, "settings.json")
SCENES_DIR = os.path.join(ROOT, "scenes")
BACKDROPS_DIR = os.path.join(ROOT, "backdrops")  # stage and loading screen photos
CALLOUTS_DIR = os.path.join(ROOT, "callouts")  # recorded pop-up voice lines
MAX_CALLOUT_SECONDS = 4.0
MAX_LINE_SECONDS = 8.0  # each voiced line must be shorter than this

TITLE = "Mono Brawl"
WIDTH, HEIGHT = 640, 360
FPS = 60

GROUND_Y = 324
NAMES = ("BLACK", "WHITE", "GOLD", "BLUE")  # fighters 1-4
MAX_FIGHTERS = 4

# How many people can play on one keyboard. 1 switches the second local player
# off (and with it Local Versus); set to 2 to bring both back. LAN is unaffected.
LOCAL_PLAYERS = 1

# Movement
GRAVITY = 0.55
MAX_FALL = 11.0
WALK_SPEED = 2.4
RUN_SPEED = 4.6
JUMP_SPEED = 11.2
FRICTION = 0.75
DOUBLE_TAP_FRAMES = 14
DASH_SPEED = 9.0
DASH_FRAMES = 10
DASH_CHARGES = 2
DASH_COOLDOWN = 20 * FPS  # starts when the last charge is used
DROP_FRAMES = 12

# Body (hurtbox), measured from the centre of the feet
BODY_W = 30
BODY_H = 90
DUCK_H = 48  # low enough for punches and roundhouses to pass over

# Fighting
MAX_HEALTH = 100
# box = (forward start, top, forward end, bottom), relative to the feet
# lunge = small step forward; chain = frame from which a punch can be cut short
ATTACKS = {
    "punch": {"startup": 4, "active": 3, "recovery": 7, "chain": 9, "damage": 6,
              "hitstun": 11, "blockstun": 9, "knockback": 1.5, "lunge": 2.0,
              "box": (10, -76, 52, -60)},
    "kick": {"startup": 11, "active": 5, "recovery": 20, "damage": 11,
             "hitstun": 22, "blockstun": 14, "knockback": 6.0, "lunge": 0.0,
             "box": (10, -54, 60, -32)},
    # Punch, punch, kick
    "roundhouse": {"startup": 5, "active": 5, "recovery": 18, "damage": 18,
                   "hitstun": 20, "blockstun": 16, "knockback": 8.0, "lunge": 3.0,
                   "box": (8, -86, 64, -48), "heavy": True},
    # Duck + kick: low, and knocks the other fighter off their feet
    "sweep": {"startup": 8, "active": 5, "recovery": 20, "damage": 8,
              "hitstun": 0, "blockstun": 12, "knockback": 2.5, "lunge": 1.0,
              "box": (8, -18, 60, 0)},
    # Run + hold a hit button: a leap that flies to the other fighter and can
    # hit until it lands. Damage grows from "damage" to "far_damage" with the
    # distance between the fighters when it starts.
    # Up + punch: knocks the other fighter into the air
    "uppercut": {"startup": 6, "active": 4, "recovery": 16, "damage": 9, "hitstun": 26,
                 "blockstun": 12, "knockback": 2.0, "lunge": 1.5, "launch": 9.5,
                 "box": (6, -104, 44, -56)},
    # A shove: no real damage, sends them back, and cannot be blocked
    "push": {"startup": 5, "active": 3, "recovery": 14, "damage": 2, "hitstun": 14,
             "blockstun": 0, "knockback": 10.0, "lunge": 1.0, "unblockable": True,
             "box": (8, -82, 42, -30)},
    # Down + punch or kick in the air: a cannonball straight down. Knocks the
    # other fighter down. Only the high guard (Up) stops it.
    "dive_bomb": {"startup": 5, "damage": 12, "hitstun": 0, "blockstun": 14,
                  "knockback": 3.0, "lunge": 0.0, "overhead": True, "heavy": True,
                  "box": (-22, -48, 22, 10)},
    "jump_punch": {"startup": 5, "damage": 8, "far_damage": 22, "hitstun": 18,
                   "blockstun": 14, "knockback": 7.0, "speed": 9.5, "lift": 7.0,
                   "box": (4, -68, 52, -24), "heavy": True},
    "flying_kick": {"startup": 4, "damage": 10, "far_damage": 26, "hitstun": 20,
                    "blockstun": 16, "knockback": 9.0, "speed": 9.5, "lift": 7.0,
                    "box": (6, -52, 60, -14), "heavy": True},
}
AIR_ATTACKS = {"punch": "jump_punch", "kick": "flying_kick"}
DIVE_BOMB_SPEED = 12.0   # falling speed of the cannonball
GRACE_FRAMES = 45        # after getting up from a knockdown: cannot be hit
# Perfect block: press Block this close before a hit lands
PARRY_WINDOW = 8
PARRY_STREAK = 3         # parries in a row that make the next one a counter
PARRY_RESET = 5 * FPS    # the streak is lost after this long without a parry
COUNTER_STAGGER = 45     # how long a countered attacker is left open
# Grabs
GRAB_STARTUP, GRAB_ACTIVE, GRAB_RECOVERY = 4, 4, 18
GRAB_BOX = (6, -82, 40, -20)
HOLD_MAX = 3 * FPS       # a hold lets go by itself after this long
BREAK_PRESSES = 6        # pushes the held fighter needs to break free
BREAK_STAGGER = 26       # the grabber is left open after a break
THROW_DAMAGE = 8
HOLD_FRAMES = 9          # hold this long while running for the leaping attack
LAND_FRAMES = 20         # recovery after a leaping attack
LEAP_NEAR = 60           # this close (or closer) does the least damage
LEAP_FAR = 440           # this far (or farther) does the most
LEAP_MIN_FLIGHT = 220    # shortest flight
LEAP_OVERSHOOT = 60      # how far past the target a miss carries
LEAP_MAX_FLIGHT = WIDTH * 3 // 4  # never farther than this
LEAP_GRAVITY = 0.05      # the gentle sag of a leap after its rise
DIVE_START = 3.0         # pressing Down mid-leap: falling speed at once...
DIVE_GRAVITY = 0.9       # ...and how fast it builds
DIVE_FORWARD = 0.55      # share of forward speed kept while diving
# A leap from a platform that connects with someone lower down
GRAVITY_MIN_DROP = 10    # how much lower they must be
GRAVITY_BONUS_PER_PIXEL = 0.1  # extra damage for each pixel of height
AIR_COOLDOWN = 5 * FPS   # shared by both leaping attacks
FLASH_FRAMES = 28        # red flash after a heavy hit
# A swept fighter lies down, then gets up. Nothing can hurt them until then.
KNOCKDOWN_FRAMES = 48
GETUP_FRAMES = 18
COMBO_WINDOW = 18  # frames after a punch in which the next press still counts

# Match flow
INTRO_FRAMES = 100
ROUND_OVER_FRAMES = 150
RESPAWN_FRAMES = 90  # Dojo and Spar: back up this long after a knockout
# Falling off the island
WATER_Y = 338          # the sea's surface
RING_OUT_DAMAGE = 25   # 100 would make a fall an instant knockout
RESPAWN_Y = 110        # dropped back in from here (feet)
SAFE_FRAMES = 90       # cannot be hurt for this long after coming back

# LAN
GAME_PORT = 50707
DISCOVERY_PORT = 50708
PROTOCOL_VERSION = 9
