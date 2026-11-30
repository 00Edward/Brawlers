"""The rules of the fight: movement, collisions, attacks and rounds.

Nothing here touches the screen, keyboard or network, so the LAN host and local
play run exactly the same code. Inputs are bit masks, one per player per frame.
"""

import os

from . import colors as palette
from . import config as C
from .levels import LEVELS

LEFT, RIGHT, UP, DOWN, SPRINT, PUNCH, KICK, BLOCK, JUMP, PUSH, GRAB = (
    1 << i for i in range(11))
ALL_INPUTS = (1 << 11) - 1

STATES = ("idle", "walk", "run", "dash", "jump", "fall", "duck", "punch", "kick",
          "roundhouse", "sweep",
          "jump_punch", "flying_kick", "land", "block", "blockstun", "hit", "down", "getup", "ko",
          "guard_up", "uppercut", "push", "dive_bomb", "stagger", "grab", "holding", "held",
          "throw")
INVULNERABLE = ("down", "getup", "ko")
LEAPS = tuple(C.AIR_ATTACKS.values())
GRAVITY_EVENTS = {"jump_punch": "gravity_punch", "flying_kick": "gravity_kick"}
PHASES = ("intro", "fight", "round_over", "match_over")
MODES = ("match", "spar", "dojo")  # rounds and a winner / free fight with a KO count / solo
EVENTS = ("parry", "counter", "shove", "grab", "throw", "break", "uppercut", "push",
          "dive_bomb", "splash", "ring_out", "punch", "kick", "roundhouse", "sweep",
          "jump_punch", "flying_kick", "smash",
          "gravity_punch", "gravity_kick", "hit", "block", "jump", "dash", "ko", "round", "fight")


def overlaps(a, b):
    """Do two (left, top, right, bottom) boxes share any area?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Fighter:
    # Everything the renderer and the LAN client need to know.
    SYNCED = ("x", "y", "vx", "vy", "facing", "health", "state", "timer",
              "on_ground", "wins", "dashes", "dash_cooldown",
              "air_cooldown", "flash", "gravity_flash", "safe", "kos", "streak")

    def __init__(self, x, facing):
        self.wins = 0
        self.kos = 0  # knockouts scored (Spar and Dojo keep count)
        self.streak = 0  # perfect parries in a row
        self.reset(x, facing)

    def reset(self, x, facing):
        self.x, self.y = float(x), float(C.GROUND_Y)
        self.vx = self.vy = 0.0
        self.facing = facing
        self.health = C.MAX_HEALTH
        self.state = "idle"
        self.timer = 0
        self.stun = 0
        self.on_ground = True
        self.has_hit = False
        self.forget_combo()
        self.prev_input = 0
        self.tap_dir = 0
        self.tap_timer = 0
        self.down_tap = 0
        self.drop_timer = 0
        self.dashes = C.DASH_CHARGES
        self.dash_cooldown = 0
        self.air_cooldown = 0
        self.flash = 0       # frames left of the red "that hurt" flash
        self.safe = 0        # frames of protection left after falling in the sea
        self.charge_timer = 0
        self.power = 0.0     # 0-1, how far away the current leap started
        self.leap_left = 0.0  # pixels the leap may still travel
        self.launch_y = float(C.GROUND_Y)  # height the leap started from
        self.diving = False
        self.dive_through = False  # Down still held: go through platforms
        self.gravity_flash = False  # the flash is for a gravity hit
        self.last_hit_by = None  # who to credit if this fighter goes down
        self.streak = 0          # perfect parries in a row
        self.streak_timer = 0    # frames until the streak is forgotten
        self.block_age = 99      # frames since Block was last pressed
        self.hold_target = None  # while holding: the index of who is held
        self.held_by = None      # while held: the index of the holder
        self.breaks = 0          # pushes made to break free of a hold

    def forget_combo(self):
        self.punches = 0      # punches in the current string
        self.combo_timer = 0  # frames left to continue it
        self.queued = []      # up to two presses made during a punch, in order
        self.charge = None    # hit button being held while running

    def set_state(self, state):
        if state != self.state:
            self.state = state
            self.timer = 0

    def hurtbox(self):
        half = C.BODY_W / 2
        height = C.DUCK_H if self.state in ("duck", "sweep") else C.BODY_H
        return (self.x - half, self.y - height, self.x + half, self.y)

    def hitbox(self):
        """The box that can hurt right now, or None."""
        attack = C.ATTACKS.get(self.state)
        if not attack or self.has_hit or self.timer < attack["startup"]:
            return None
        # Leaping attacks stay dangerous until they land.
        if "active" in attack and self.timer >= attack["startup"] + attack["active"]:
            return None
        near, top, far, bottom = attack["box"]
        x1, x2 = self.x + near * self.facing, self.x + far * self.facing
        return (min(x1, x2), self.y + top, max(x1, x2), self.y + bottom)


def spawn_points(level, count):
    """Where each fighter starts. Two use the stage's own spots; more are
    spread evenly over the floor."""
    if count == 2:
        return tuple(LEVELS[level]["spawns"])
    left, right = LEVELS[level].get("ground", (0, C.WIDTH))
    left, right = left + 70, right - 70
    if count == 1:
        return ((left + right) / 2,)
    return tuple(left + (right - left) * i / (count - 1) for i in range(count))


class Match:
    def __init__(self, level=0, rounds_to_win=2, round_seconds=99, practice=False,
                 backdrop=None, fighters=2, mode=None, dummies=()):
        """mode "match": rounds and a winner. "spar": no rounds or clock,
        knocked-out fighters come back and knockouts are counted. "dojo"
        (practice=True): spar for one player against a dummy, who cannot
        hurt themselves by falling in the sea. dummies: fighters nobody
        controls; they stand still and never attack."""
        self.mode = mode or ("dojo" if practice else "match")
        if self.mode not in MODES or not 1 <= fighters <= C.MAX_FIGHTERS:
            raise ValueError("bad mode or fighter count")
        if self.mode == "dojo" and not dummies:
            dummies = (1,)
        self.dummies = frozenset(i for i in dummies if 0 <= i < fighters)
        if self.free:
            rounds_to_win = round_seconds = 0
        self.level = level
        self.backdrop = backdrop  # photo file name in backdrops/, or None
        self.rounds_to_win = rounds_to_win
        self.round_seconds = round_seconds  # 0 means no time limit
        spawns = spawn_points(level, fighters)
        middle = C.WIDTH / 2
        self.fighters = [Fighter(x, 1 if x <= middle else -1) for x in spawns]
        self.colors = [""] * fighters  # "#RRGGBB" a player chose, or "" for the default
        self.round = 0
        self.winner = None      # match winner: fighter index
        self.round_winner = None
        self.events = []        # (name, x, y) created by the latest step
        self.phase = "intro"
        self.phase_timer = 0
        self.time_left = 0
        self.start_round()
        if self.free:
            self.phase = "fight"

    def color(self, i):
        """The colour to draw fighter i in."""
        from .sprites import COLORS
        chosen = palette.parse(self.colors[i]) if i < len(self.colors) else None
        return chosen or COLORS[i % len(COLORS)]

    @property
    def practice(self):
        return self.mode == "dojo"

    @property
    def free(self):
        """No rounds, no clock: fighters just come back after a knockout."""
        return self.mode in ("spar", "dojo")

    def spawn(self, i):
        return spawn_points(self.level, len(self.fighters))[i]

    def nearest(self, i, direction=0):
        """The closest other fighter still standing (ahead of fighter i, if a
        direction is given and someone is there)."""
        me = self.fighters[i]
        others = [f for j, f in enumerate(self.fighters) if j != i]
        if not others:  # alone in the Dojo
            return me
        standing = [f for f in others if f.state != "ko"] or others
        if direction:
            ahead = [f for f in standing if (f.x - me.x) * direction > 0]
            standing = ahead or standing
        return min(standing, key=lambda f: abs(f.x - me.x) + abs(f.y - me.y) * 0.5)

    @property
    def platforms(self):
        return LEVELS[self.level]["platforms"]

    @property
    def ground(self):
        """(left, right) of the floor."""
        return LEVELS[self.level].get("ground", (0, C.WIDTH))

    def over_ground(self, x):
        left, right = self.ground
        return left <= x <= right

    def start_round(self):
        for i, fighter in enumerate(self.fighters):
            x = self.spawn(i)
            fighter.reset(x, 1 if x <= C.WIDTH / 2 else -1)
        self.round += 1
        self.round_winner = None
        self.phase = "intro"
        self.phase_timer = 0
        self.time_left = self.round_seconds * C.FPS
        self.events.append(("round", C.WIDTH / 2, C.HEIGHT / 2))

    # ------------------------------------------------------------------ frame
    def step(self, inputs):
        """Advance one frame. inputs = one mask per fighter (missing ones are 0)."""
        self.events = []
        if self.phase == "match_over":
            return
        self.phase_timer += 1
        fighting = self.phase == "fight"
        inputs = [0 if i in self.dummies or i >= len(inputs) else inputs[i]
                  for i in range(len(self.fighters))]
        for i, fighter in enumerate(self.fighters):
            mask = inputs[i] if fighting else 0
            self._control(fighter, self.nearest(i), mask, i)
            # Remember the real keys so a button held through the intro
            # does not count as a fresh press when the fight starts.
            fighter.prev_input = inputs[i]
            self._physics(fighter)
        self._place_held()
        self._push_apart()
        for i, fighter in enumerate(self.fighters):
            if fighter.y > C.HEIGHT + 40 and fighter.state != "ko":
                self._ring_out(i)

        if self.phase == "intro":
            if self.phase_timer >= C.INTRO_FRAMES:
                self.phase, self.phase_timer = "fight", 0
                self.events.append(("fight", C.WIDTH / 2, C.HEIGHT / 2))
        elif self.phase == "fight":
            self._resolve_hits()
            self._resolve_grabs()
            if self.free:
                self._respawn_knocked_out()
            else:
                self._check_round_end()
        elif self.phase == "round_over":
            if self.phase_timer >= C.ROUND_OVER_FRAMES:
                if self.winner is not None:
                    self.phase = "match_over"
                else:
                    self.start_round()

    # --------------------------------------------------------------- controls
    def _control(self, f, other, mask, index=0):
        pressed = mask & ~f.prev_input
        direction = (1 if mask & RIGHT else 0) - (1 if mask & LEFT else 0)
        double_tap = self._double_tap(f, pressed)
        double_down = bool(pressed & DOWN and f.down_tap)
        if pressed & DOWN:
            f.down_tap = C.DOUBLE_TAP_FRAMES
        elif f.down_tap:
            f.down_tap -= 1
        if f.dash_cooldown:
            f.dash_cooldown -= 1
            if not f.dash_cooldown:
                f.dashes = C.DASH_CHARGES
        if f.drop_timer:
            f.drop_timer -= 1
        f.timer += 1
        if f.combo_timer:
            f.combo_timer -= 1
            if not f.combo_timer:
                f.punches = 0

        toward_other = 1 if other.x >= f.x else -1
        if f.air_cooldown:
            f.air_cooldown -= 1
        if f.flash:
            f.flash -= 1
        if f.safe:
            f.safe -= 1
        f.block_age = 0 if pressed & BLOCK else min(99, f.block_age + 1)
        if f.streak_timer:
            f.streak_timer -= 1
            if not f.streak_timer:
                f.streak = 0

        if f.state == "ko":
            self._slow(f)
            return
        if f.state in ("hit", "blockstun", "stagger"):
            self._slow(f)
            if f.timer < f.stun:
                return
            f.set_state("idle")
        elif f.state == "down":
            self._slow(f)
            if f.on_ground and f.timer >= C.KNOCKDOWN_FRAMES:
                f.set_state("getup")
            return
        elif f.state == "getup":
            self._slow(f)
            if f.timer < C.GETUP_FRAMES:
                return
            f.set_state("idle")
            f.safe = max(f.safe, C.GRACE_FRAMES)  # no being knocked straight back down
        elif f.state == "dive_bomb":
            return  # committed until landing
        elif f.state == "grab":
            self._slow(f)
            if f.timer < C.GRAB_STARTUP + C.GRAB_ACTIVE + C.GRAB_RECOVERY:
                return
            f.set_state("idle")
        elif f.state == "throw":
            self._slow(f)
            if f.timer < 18:
                return
            f.set_state("idle")
        elif f.state == "holding":
            self._hold(f, index, mask, pressed)
            return
        elif f.state == "held":
            self._struggle(f, index, pressed)
            return
        elif f.state in LEAPS:
            if mask & DOWN:  # a press or a hold: dive
                f.diving = True
            f.dive_through = bool(mask & DOWN)
            return  # otherwise committed until landing
        elif f.state == "land":
            self._slow(f)
            if f.timer < C.LAND_FRAMES:
                return
            f.set_state("idle")
        elif f.state in C.ATTACKS:
            attack = C.ATTACKS[f.state]
            self._slow(f)
            if f.state == "punch":
                # Remember presses made during a punch, so a quickly tapped
                # punch, punch, kick comes out in full.
                for bit, name in ((PUNCH, "punch"), (KICK, "kick")):
                    if pressed & bit and len(f.queued) < 2:
                        f.queued.append("sweep" if bit == KICK and mask & DOWN else name)
                # The first punch can be cut short by a second, and the second
                # by a kick. Anything else waits for the punch to finish.
                follow_up = "punch" if f.punches == 1 else "kick"
                if f.queued and f.timer >= attack["chain"] and f.queued[0] == follow_up:
                    self._attack(f, f.queued.pop(0), toward_other)
                    return
            if f.timer < attack["startup"] + attack["active"] + attack["recovery"]:
                return
            f.set_state("idle")
            if f.queued and not (mask & BLOCK and f.on_ground):
                self._attack(f, f.queued.pop(0), toward_other)
                return
            f.queued = []
        elif f.state == "dash":
            if f.timer < C.DASH_FRAMES:
                return
            f.vx = 0.0
            f.set_state("idle")

        if mask & BLOCK and f.on_ground:
            f.charge = None
            f.set_state("block")
            f.facing = toward_other
            f.vx = 0.0
            return
        if pressed & PUSH:
            f.charge = None
            f.queued = []
            self._attack(f, "push", toward_other)
            return
        if pressed & GRAB and f.on_ground:
            f.charge = None
            f.state, f.timer, f.has_hit = "grab", 0, False
            f.facing = toward_other
            f.vx = 0.0
            self.events.append(("push", f.x, f.y - 60))
            return
        # Up + punch on the ground: uppercut. Down + punch or kick in the
        # air: dive bomb.
        if pressed & PUNCH and mask & UP and f.on_ground:
            f.charge = None
            self._attack(f, "uppercut", toward_other)
            return
        if pressed & (PUNCH | KICK) and mask & DOWN and not f.on_ground:
            f.charge = None
            self._attack(f, "dive_bomb", f.facing)
            return
        sprinting = bool(direction) and bool(mask & SPRINT) and f.on_ground \
            and not mask & DOWN
        if f.charge and self._charge(f, index, mask, pressed, direction, sprinting):
            return
        # A press only: holding a button never repeats it.
        for bit, name in ((PUNCH, "punch"), (KICK, "kick")):
            # While running, wait to see whether the button is tapped or held.
            # The combo's finishing kick never waits.
            if pressed & bit and sprinting and not f.air_cooldown and not f.charge \
                    and not (name == "kick" and f.punches >= 2):
                f.charge, f.charge_timer = name, 0
                break
            if pressed & bit and not f.charge:
                if bit == KICK and mask & DOWN and f.on_ground:
                    name = "sweep"
                f.queued = []
                self._attack(f, name, toward_other)
                return

        if double_tap and f.dashes:
            f.charge = None
            self._dash(f, double_tap)
            return

        if mask & DOWN and f.on_ground and not pressed & JUMP:
            if double_down and f.y < C.GROUND_Y:  # drop off a platform
                f.drop_timer = C.DROP_FRAMES
                f.on_ground = False
                f.set_state("fall")
            else:
                f.set_state("duck")
                f.facing = toward_other
                f.vx = 0.0
            return

        # Holding Up on the ground: the high guard, against attacks from above.
        if mask & UP and f.on_ground and not direction and not pressed & JUMP:
            f.set_state("guard_up")
            f.facing = toward_other
            f.vx = 0.0
            return

        running = bool(direction) and bool(mask & SPRINT)
        f.vx = direction * (C.RUN_SPEED if running else C.WALK_SPEED)
        f.facing = direction if running else toward_other

        if pressed & JUMP and f.on_ground:
            f.vy = -C.JUMP_SPEED
            f.on_ground = False
            self.events.append(("jump", f.x, f.y))

        if not f.on_ground:
            f.set_state("jump" if f.vy < 0 else "fall")
        elif direction:
            f.set_state("run" if running else "walk")
        else:
            f.set_state("idle")

    def _charge(self, f, index, mask, pressed, direction, sprinting):
        """A hit button pressed while running. True if an attack came out."""
        other = self.nearest(index, direction)
        toward_other = 1 if other.x >= f.x else -1
        bit = PUNCH if f.charge == "punch" else KICK
        if pressed & JUMP:
            f.charge = None  # jumping instead
            return False
        name = f.charge
        if not mask & bit or not sprinting:  # just a tap: the normal attack
            f.charge = None
            self._attack(f, name, toward_other)
            return True
        f.charge_timer += 1
        if f.charge_timer < C.HOLD_FRAMES:
            return False  # keep running
        f.charge = None
        self._aim_leap(f, other, direction)
        self._attack(f, C.AIR_ATTACKS[name], direction)
        return True

    def _aim_leap(self, f, other, direction):
        """Decide how far to fly and how hard to hit, from the starting gap."""
        gap = abs(other.x - f.x)
        f.power = max(0.0, min(1.0, (gap - C.LEAP_NEAR) / (C.LEAP_FAR - C.LEAP_NEAR)))
        ahead = (other.x - f.x) * direction > 0
        reach = gap + C.LEAP_OVERSHOOT if ahead else C.LEAP_MIN_FLIGHT
        f.leap_left = float(max(C.LEAP_MIN_FLIGHT, min(C.LEAP_MAX_FLIGHT, reach)))
        f.launch_y = f.y
        f.diving = False

    def _attack(self, f, name, facing):
        """Start an attack. A kick after two punches becomes a roundhouse."""
        if name == "kick" and f.punches >= 2:
            name = "roundhouse"
        attack = C.ATTACKS[name]
        if name == "punch":
            f.punches += 1
            f.combo_timer = (attack["startup"] + attack["active"] + attack["recovery"]
                             + C.COMBO_WINDOW)
        else:
            f.forget_combo()
        f.state, f.timer, f.has_hit = name, 0, False
        f.facing = facing
        f.charge = None
        if name in LEAPS:
            f.vx, f.vy = facing * attack["speed"], -attack["lift"]
            f.on_ground = False
            f.air_cooldown = C.AIR_COOLDOWN
        elif f.on_ground:
            f.vx = facing * attack["lunge"]
        self.events.append((name, f.x, f.y - 60))

    def _double_tap(self, f, pressed):
        """-1 or 1 on the frame a direction is tapped twice quickly, else 0."""
        if f.tap_timer:
            f.tap_timer -= 1
        tapped = 1 if pressed & RIGHT else -1 if pressed & LEFT else 0
        if not tapped:
            return 0
        if tapped == f.tap_dir and f.tap_timer:
            f.tap_timer = 0  # the next dash needs two fresh taps
            return tapped
        f.tap_dir, f.tap_timer = tapped, C.DOUBLE_TAP_FRAMES
        return 0

    def _dash(self, f, direction):
        f.dashes -= 1
        if not f.dashes:
            f.dash_cooldown = C.DASH_COOLDOWN
        f.state, f.timer = "dash", 0
        f.facing = direction
        f.vx, f.vy = direction * C.DASH_SPEED, 0.0
        self.events.append(("dash", f.x, f.y))

    def _slow(self, f):
        if f.on_ground:
            f.vx *= C.FRICTION
            if abs(f.vx) < 0.1:
                f.vx = 0.0

    # ---------------------------------------------------------------- physics
    def _physics(self, f):
        old_x, old_y = f.x, f.y
        if f.state == "ko" and f.y >= C.HEIGHT + 40:
            return  # sunk
        if f.state in LEAPS:
            self._fly(f)
        elif f.state == "dive_bomb":
            if f.timer < C.ATTACKS["dive_bomb"]["startup"]:
                f.vy = min(f.vy, 0.0) * 0.5  # hang for a moment, curled up
            else:
                f.vy = C.DIVE_BOMB_SPEED
            f.vx *= 0.85
        elif f.state in ("held",):
            return  # placed by whoever is holding them
        elif f.state == "dash":
            f.vy = 0.0  # a dash travels level, even in mid-air
        else:
            f.vy = min(f.vy + C.GRAVITY, C.MAX_FALL)
        f.x += f.vx
        f.y += f.vy

        half = C.BODY_W / 2
        f.x = max(half, min(C.WIDTH - half, f.x))
        if f.state in LEAPS and f.x in (half, C.WIDTH - half):
            f.leap_left = 0.0  # a wall ends the flight

        landed = False
        if f.vy >= 0:
            if not f.drop_timer:
                # Highest surface first. Only a fall from above lands, so
                # platforms can be jumped through from underneath.
                for px, py, width in sorted(self.platforms, key=lambda p: p[1]):
                    # A dive goes down through the platform it started on, and
                    # through every platform while Down is held.
                    if f.state in LEAPS and f.diving and (f.dive_through or py == f.launch_y):
                        continue
                    if old_y <= py <= f.y and f.x + half > px and f.x - half < px + width:
                        f.y, landed = float(py), True
                        break
            # The floor only holds you while your middle is over it.
            if not landed and f.y >= C.GROUND_Y and old_y <= C.GROUND_Y \
                    and self.over_ground(f.x):
                f.y, landed = float(C.GROUND_Y), True
        # Below the floor, the island's sides are solid rock.
        left, right = self.ground
        if f.y > C.GROUND_Y + 1 and f.x + half > left and f.x - half < right:
            f.x = left - half if old_x < (left + right) / 2 else right + half
            f.vx = 0.0
            if f.state in LEAPS:
                f.leap_left = 0.0
        if landed:
            f.vy = 0.0
            if f.state in ("jump", "fall"):
                f.set_state("idle")
            elif f.state in LEAPS or f.state == "dive_bomb":
                f.set_state("land")
                f.vx *= 0.3
        f.on_ground = landed

    def _fly(self, f):
        """Speeds for this frame of a leaping attack."""
        if not f.has_hit:  # contact has already slowed it
            # Ease off at the end, never travelling past the allowed distance.
            speed = C.ATTACKS[f.state]["speed"] * (C.DIVE_FORWARD if f.diving else 1)
            step = min(speed, f.leap_left * 0.2 + 0.5, max(0.0, f.leap_left))
            f.vx = f.facing * step
        f.leap_left -= abs(f.vx)
        if f.diving:
            f.vy = max(f.vy + C.DIVE_GRAVITY, C.DIVE_START)
        elif f.vy >= 0 and f.leap_left > 0 and not f.has_hit:
            f.vy += C.LEAP_GRAVITY
        else:
            f.vy += C.GRAVITY
        f.vy = min(f.vy, C.MAX_FALL)

    def _push_apart(self):
        """Fighters are solid: they cannot stand inside each other."""
        for _ in range(2):
            for i, a in enumerate(self.fighters):
                for b in self.fighters[i + 1:]:
                    self._separate(a, b)

    def _separate(self, a, b):
        if "ko" in (a.state, b.state) or abs(a.y - b.y) >= C.BODY_H * 0.7:
            return
        if "held" in (a.state, b.state):
            return
        gap = b.x - a.x
        overlap = C.BODY_W - abs(gap)
        if overlap <= 0:
            return
        sign = 1 if gap >= 0 else -1
        half = C.BODY_W / 2
        low, high = half, C.WIDTH - half
        a.x = max(low, min(high, a.x - sign * overlap / 2))
        b.x = max(low, min(high, b.x + sign * overlap / 2))
        # Against a wall one side cannot move, so the other takes the rest.
        rest = C.BODY_W - abs(b.x - a.x)
        if rest > 0:
            if a.x in (low, high):
                b.x = max(low, min(high, b.x + sign * rest))
            else:
                a.x = max(low, min(high, a.x - sign * rest))

    # ----------------------------------------------------------------- combat
    def _resolve_hits(self):
        # Find every hit before applying any, so nobody has priority and
        # attacks landing on the same frame trade. One swing can catch
        # several fighters at once.
        hits = []
        for i, attacker in enumerate(self.fighters):
            box = attacker.hitbox()
            if not box:
                continue
            for j, defender in enumerate(self.fighters):
                if j != i and defender.state not in INVULNERABLE and not defender.safe \
                        and overlaps(box, defender.hurtbox()):
                    hits.append((i, attacker, defender, C.ATTACKS[attacker.state], box))
        struck = set()
        for i, attacker, defender, attack, box in hits:
            if i not in struck:
                struck.add(i)
                attacker.has_hit = True
                if attacker.state in LEAPS:
                    attacker.vx *= 0.25  # contact stops the flight
            defender.last_hit_by = i
            self._apply_hit(attacker, defender, attack, box)

    def _apply_hit(self, attacker, defender, attack, box):
        away = 1 if defender.x > attacker.x else -1 if defender.x < attacker.x else attacker.facing
        # Effects appear where the limb meets the body.
        hurt = defender.hurtbox()
        x = (max(box[0], hurt[0]) + min(box[2], hurt[2])) / 2
        y = (max(box[1], hurt[1]) + min(box[3], hurt[3])) / 2
        from_above = not attacker.on_ground and attacker.y < defender.y - 20
        high_guard = defender.state == "guard_up" and defender.on_ground and from_above
        guarded = (defender.state in ("block", "blockstun") and defender.on_ground
                   and defender.facing == -away and not attack.get("overhead")
                   and not attack.get("unblockable"))
        if guarded and defender.state == "block" and defender.block_age <= C.PARRY_WINDOW:
            self._parry(attacker, defender, away, x, y)
            return
        defender.timer = 0
        defender.forget_combo()
        if guarded or high_guard:
            defender.state, defender.stun = "blockstun", attack["blockstun"]
            defender.vx = away * attack["knockback"] * 0.6
            self.events.append(("block", x, y))
            return
        defender.streak = defender.streak_timer = 0
        self._release(defender)
        damage = attack["damage"]
        if "far_damage" in attack:
            damage = round(damage + (attack["far_damage"] - damage) * attacker.power)
        # Gravity bonus: leapt from above the ground, struck someone lower.
        callout = None
        for name, event in GRAVITY_EVENTS.items():
            drop = defender.y - attacker.launch_y
            if attack is C.ATTACKS[name] and attacker.launch_y < C.GROUND_Y \
                    and drop >= C.GRAVITY_MIN_DROP:
                damage += round(drop * C.GRAVITY_BONUS_PER_PIXEL)
                callout = event
        defender.health = max(0, defender.health - damage)
        defender.vx = away * attack["knockback"]
        self.events.append(("shove" if attack is C.ATTACKS["push"] else "hit", x, y))
        if attack.get("heavy"):
            defender.flash = C.FLASH_FRAMES
            defender.gravity_flash = callout is not None
            self.events.append(("smash", x, y))
        if callout:
            self.events.append((callout, x, y))
        if defender.health == 0:
            defender.state = "ko"
            defender.vy = -5.0
            self.events.append(("ko", x, y))
            self._credit(defender)
        elif attack is C.ATTACKS["sweep"]:
            defender.state = "down"
            defender.vy = -3.0
        elif attack is C.ATTACKS["dive_bomb"]:
            # Knocked downward: straight to the floor, then a knockdown.
            defender.state = "down"
            defender.vy = max(defender.vy, 9.0)
            defender.vx = away * 2.0
        elif attack is C.ATTACKS["uppercut"]:
            defender.state, defender.stun = "hit", attack["hitstun"]
            defender.vy = -attack["launch"]
            defender.on_ground = False
        else:
            defender.state, defender.stun = "hit", attack["hitstun"]
            if not defender.on_ground:
                defender.vy = -3.0

    # ----------------------------------------------------------------- rounds
    def _parry(self, attacker, defender, away, x, y):
        """A perfect block: no blockstun at all. Every third in a row is a
        counter that leaves the attacker wide open."""
        defender.streak += 1
        defender.streak_timer = C.PARRY_RESET
        self.events.append(("parry", x, y))
        if defender.streak >= C.PARRY_STREAK:
            defender.streak = 0
            attacker.forget_combo()
            attacker.state, attacker.timer = "stagger", 0
            attacker.stun = C.COUNTER_STAGGER
            attacker.vx = -away * 3.0
            self.events.append(("counter", x, y))
        else:
            attacker.vx = -away * 2.0

    def _resolve_grabs(self):
        """A grab that reaches someone standing turns into a hold."""
        for i, f in enumerate(self.fighters):
            if f.state != "grab" or f.has_hit:
                continue
            if not C.GRAB_STARTUP <= f.timer < C.GRAB_STARTUP + C.GRAB_ACTIVE:
                continue
            near, top, far, bottom = C.GRAB_BOX
            x1, x2 = f.x + near * f.facing, f.x + far * f.facing
            box = (min(x1, x2), f.y + top, max(x1, x2), f.y + bottom)
            for j, target in enumerate(self.fighters):
                if j == i or not target.on_ground or target.safe \
                        or target.state in INVULNERABLE + ("held", "holding", "dive_bomb") \
                        or not overlaps(box, target.hurtbox()):
                    continue
                f.has_hit = True
                f.state, f.timer, f.hold_target = "holding", 0, j
                target.forget_combo()
                self._release(target)
                target.state, target.timer = "held", 0
                target.held_by, target.breaks = i, 0
                target.vx = target.vy = 0.0
                target.facing = -f.facing
                target.last_hit_by = i
                self.events.append(("grab", (f.x + target.x) / 2, f.y - 60))
                break

    def _place_held(self):
        """A held fighter stays right in front of whoever holds them."""
        for f in self.fighters:
            if f.state == "holding" and f.hold_target is not None:
                target = self.fighters[f.hold_target]
                if target.state == "held":
                    half = C.BODY_W / 2
                    target.x = max(half, min(C.WIDTH - half, f.x + f.facing * 32))
                    target.y, target.on_ground = f.y, f.on_ground

    def _hold(self, f, index, mask, pressed):
        """Keep holding while Grab is held. Punch or kick throws."""
        self._slow(f)
        target = self.fighters[f.hold_target] if f.hold_target is not None else None
        if target is None or target.state != "held" or target.held_by != index:
            self._let_go(f)
            return
        if pressed & (PUNCH | KICK):
            self._throw(f, index, target)
        elif not mask & GRAB or f.timer >= C.HOLD_MAX:
            self._let_go(f)
            target.set_state("idle")
            target.held_by = None

    def _let_go(self, f):
        f.hold_target = None
        f.set_state("idle")

    def _release(self, f):
        """f is no longer holding or held (it was hit, thrown or broke free)."""
        if f.state == "holding" and f.hold_target is not None:
            target = self.fighters[f.hold_target]
            if target.state == "held":
                target.set_state("idle")
                target.held_by = None
        f.hold_target = None
        f.held_by = None

    def _throw(self, f, index, target):
        away = f.facing
        f.hold_target = None
        f.state, f.timer = "throw", 0
        target.held_by = None
        target.state, target.timer = "down", 0
        target.vx, target.vy = away * 7.0, -6.0
        target.on_ground = False
        target.health = max(0, target.health - C.THROW_DAMAGE)
        target.last_hit_by = index
        self.events.append(("throw", target.x, target.y - 50))
        if target.health == 0:
            target.state = "ko"
            self.events.append(("ko", target.x, target.y - 50))
            self._credit(target)

    def _struggle(self, f, index, pressed):
        """Held: press Push again and again to break free and shove them away."""
        holder = self.fighters[f.held_by] if f.held_by is not None else None
        if holder is None or holder.state != "holding" or holder.hold_target != index:
            f.held_by = None
            f.set_state("idle")
            return
        if pressed & PUSH:
            f.breaks += 1
            if f.breaks >= C.BREAK_PRESSES:
                away = 1 if holder.x > f.x else -1
                holder.hold_target = None
                holder.state, holder.timer, holder.stun = "stagger", 0, C.BREAK_STAGGER
                holder.vx = away * 9.0
                f.held_by = None
                f.set_state("idle")
                self.events.append(("break", (f.x + holder.x) / 2, f.y - 60))

    def _credit(self, loser):
        """A knockout counts for whoever hit the fighter last."""
        if loser.last_hit_by is not None:
            self.fighters[loser.last_hit_by].kos += 1

    def _ring_out(self, i):
        """Fell into the sea: lose some health and drop back onto the island."""
        f = self.fighters[i]
        self.events.append(("splash", max(10, min(C.WIDTH - 10, f.x)), C.WATER_Y))
        hurt = self.phase == "fight" and not (self.practice and i == 0)
        if hurt:
            f.health = max(0, f.health - C.RING_OUT_DAMAGE)
        f.forget_combo()
        self._release(f)
        f.vx = f.vy = 0.0
        f.leap_left, f.diving, f.dive_through = 0.0, False, False
        f.drop_timer = 0
        if f.health == 0:
            f.set_state("ko")
            f.y = C.HEIGHT + 40.0  # stays under the water
            self.events.append(("ko", f.x, C.WATER_Y))
            self._credit(f)
            return
        self.events.append(("ring_out", f.x, C.WATER_Y))
        f.x = float(self.spawn(i))
        f.y = float(C.RESPAWN_Y)
        f.on_ground = False
        f.set_state("fall")
        f.safe = C.SAFE_FRAMES

    def _respawn_knocked_out(self):
        """Dojo and Spar: a knocked-out fighter gets back up, a little later."""
        for i, f in enumerate(self.fighters):
            if f.state == "ko" and f.timer >= C.RESPAWN_FRAMES:
                x = self.spawn(i)
                other = self.nearest(i)
                f.reset(x, 1 if other.x >= x else -1)
                if self.mode == "spar":
                    f.safe = C.SAFE_FRAMES  # no hitting someone as they appear
                self.events.append(("round", f.x, f.y))

    def _check_round_end(self):
        """A round ends when one fighter (or none) is left standing, or the
        clock runs out; then the most health wins."""
        timed_out = False
        if self.round_seconds:
            self.time_left = max(0, self.time_left - 1)
            timed_out = self.time_left == 0
        standing = [i for i, f in enumerate(self.fighters) if f.health > 0]
        if len(standing) > 1 and not timed_out:
            return
        if standing:
            best = max(self.fighters[i].health for i in standing)
            leaders = [i for i in standing if self.fighters[i].health == best]
            if len(leaders) == 1:  # a tie is a draw: nobody scores
                self.round_winner = leaders[0]
                champion = self.fighters[self.round_winner]
                champion.wins += 1
                if champion.wins >= self.rounds_to_win:
                    self.winner = self.round_winner
        self.phase, self.phase_timer = "round_over", 0

    # ---------------------------------------------------------------- network
    def snapshot(self):
        return {
            "level": self.level, "backdrop": self.backdrop, "mode": self.mode,
            "dummies": sorted(self.dummies), "colors": list(self.colors),
            "rounds_to_win": self.rounds_to_win,
            "round_seconds": self.round_seconds, "round": self.round,
            "winner": self.winner, "round_winner": self.round_winner,
            "phase": self.phase, "phase_timer": self.phase_timer,
            "time_left": self.time_left,
            "fighters": [[getattr(f, name) for name in Fighter.SYNCED]
                         for f in self.fighters],
            "events": [[n, round(x), round(y)] for n, x, y in self.events],
        }

    def apply_snapshot(self, data):
        """Copy a host snapshot. Raises ValueError, KeyError or TypeError if
        the data is not a sensible snapshot; nothing is changed in that case."""
        level = int(data["level"])
        if not 0 <= level < len(LEVELS) or data["phase"] not in PHASES \
                or data["mode"] not in MODES:
            raise ValueError("bad level, phase or mode")
        count = len(data["fighters"])
        if not 1 <= count <= C.MAX_FIGHTERS:
            raise ValueError("bad fighter count")
        winners = []
        for key in ("winner", "round_winner"):
            value = data[key]
            if value is not None and (type(value) is not int or not 0 <= value < count):
                raise ValueError("bad winner")
            winners.append(value)
        dummies = frozenset(int(i) for i in data["dummies"] if 0 <= int(i) < count)
        numbers = [int(data[k]) for k in ("rounds_to_win", "round_seconds", "round",
                                          "phase_timer", "time_left")]
        rows = []
        for row in data["fighters"]:
            (x, y, vx, vy, facing, health, state, timer, ground, wins, dashes, cooldown,
             air, flash, gravity, safe, kos, streak) = row
            if state not in STATES or facing not in (-1, 1):
                raise ValueError("bad fighter")
            rows.append((float(x), float(y), float(vx), float(vy), facing,
                         int(health), state, int(timer), bool(ground), int(wins),
                         int(dashes), int(cooldown), int(air), int(flash), bool(gravity),
                         int(safe), int(kos), int(streak)))
        events = [(n, float(x), float(y)) for n, x, y in data["events"] if n in EVENTS]
        # Only ever a plain picture name; anything else just means no photo.
        backdrop = data.get("backdrop")
        if not (isinstance(backdrop, str) and 0 < len(backdrop) <= 100
                and backdrop == os.path.basename(backdrop) and not backdrop.startswith(".")
                and not any(c in backdrop for c in "/\\:")):
            backdrop = None

        self.level, self.phase = level, data["phase"]
        self.mode, self.dummies = data["mode"], dummies
        if len(self.fighters) != count:
            self.fighters = [Fighter(0, 1) for _ in range(count)]
        chosen = data.get("colors")
        chosen = chosen if isinstance(chosen, list) else []
        self.colors = [palette.clean(chosen[i]) if i < len(chosen) else "" for i in range(count)]
        self.backdrop = backdrop
        self.winner, self.round_winner = winners
        (self.rounds_to_win, self.round_seconds, self.round,
         self.phase_timer, self.time_left) = numbers
        for fighter, row in zip(self.fighters, rows):
            for name, value in zip(Fighter.SYNCED, row):
                setattr(fighter, name, value)
        self.events = events
