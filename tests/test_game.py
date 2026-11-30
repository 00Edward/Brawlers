"""Run with:  python -m unittest discover -s tests"""

import json
import os
import random
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import audio, config as C, fight, lobby, menus, net, render, settings, sim  # noqa: E402
from game.app import App  # noqa: E402


def fighting_match(level=0, **kw):
    match = sim.Match(level, **kw)
    for _ in range(C.INTRO_FRAMES):
        match.step((0, 0))
    assert match.phase == "fight"
    return match


LEVEL0_TOP = min(sim.LEVELS[0]["platforms"], key=lambda p: p[1])


def run(match, frames, a=0, b=0):
    events = []
    for _ in range(frames):
        match.step((a, b))
        events += [e[0] for e in match.events]
    return events


def face_off(match, gap=44):
    a, b = match.fighters
    a.x, b.x = 300.0, 300.0 + gap
    return a, b


class Movement(unittest.TestCase):
    def test_sprint_key_is_faster_than_walking(self):
        distances = []
        for mask in (sim.RIGHT, sim.RIGHT | sim.SPRINT):
            match = fighting_match()
            start = match.fighters[0].x
            run(match, 20, mask)
            distances.append(match.fighters[0].x - start)
        self.assertGreater(distances[1], distances[0] * 1.5)

    def double_tap(self, match, button=sim.RIGHT):
        events = run(match, 2, button) + run(match, 2) + run(match, 1, button)
        events += run(match, C.DASH_FRAMES + 2)
        run(match, C.DOUBLE_TAP_FRAMES)
        return events.count("dash")

    def test_two_dashes_then_a_twenty_second_cooldown(self):
        match = fighting_match()
        f = match.fighters[0]
        f.x = 100.0
        self.assertEqual(self.double_tap(match), 1)
        self.assertGreater(f.x - 100, C.DASH_SPEED * C.DASH_FRAMES)
        self.assertEqual((f.dashes, f.dash_cooldown), (1, 0))
        self.assertEqual(self.double_tap(match, sim.LEFT), 1)
        self.assertEqual(f.dashes, 0)
        self.assertGreater(f.dash_cooldown, 19 * C.FPS)
        self.assertEqual(self.double_tap(match), 0)
        run(match, f.dash_cooldown - 1)
        self.assertEqual((f.dashes, f.dash_cooldown), (0, 1))
        run(match, 1)
        self.assertEqual((f.dashes, f.dash_cooldown), (C.DASH_CHARGES, 0))

    def test_slow_taps_and_single_presses_do_not_dash(self):
        match = fighting_match()
        events = run(match, 2, sim.RIGHT) + run(match, C.DOUBLE_TAP_FRAMES + 2)
        events += run(match, 30, sim.RIGHT)
        self.assertNotIn("dash", events)

    def test_air_dash_stays_level(self):
        match = fighting_match()
        f = match.fighters[0]
        run(match, 1, sim.JUMP)
        run(match, 6)
        run(match, 1, sim.RIGHT)
        run(match, 2)
        run(match, 1, sim.RIGHT)
        height = f.y
        run(match, C.DASH_FRAMES - 1)
        self.assertEqual((f.state, f.y), ("dash", height))
        run(match, 60)
        self.assertEqual(f.y, C.GROUND_Y)

    def test_walls_stop_fighters(self):
        match = fighting_match()
        run(match, 400, sim.LEFT, sim.RIGHT)
        a, b = match.fighters
        self.assertEqual(a.x, C.BODY_W / 2)
        self.assertEqual(b.x, C.WIDTH - C.BODY_W / 2)

    def test_fighters_cannot_overlap(self):
        match = fighting_match()
        run(match, 200, sim.RIGHT, sim.LEFT)
        a, b = match.fighters
        self.assertGreaterEqual(b.x - a.x, C.BODY_W - 0.01)

    def test_every_platform_is_reachable_and_holds(self):
        for level in range(len(sim.LEVELS)):
            match = sim.Match(level)
            for px, py, width in match.platforms:
                below = [y for x, y, w in match.platforms if y > py] + [C.GROUND_Y]
                rise = min(y - py for y in below)
                peak = C.JUMP_SPEED ** 2 / (2 * C.GRAVITY)
                self.assertGreater(peak - 6, rise, f"level {level} platform {px},{py}")
                match = fighting_match(level)
                f = match.fighters[0]
                f.x, f.y = px + width / 2, py - 40.0
                run(match, 60)
                self.assertEqual((f.y, f.on_ground), (py, True))

    def test_jump_through_from_below_and_drop_down(self):
        match = fighting_match(0)
        f = match.fighters[0]
        px, py, width = match.platforms[0]
        f.x = px + width / 2
        run(match, 1, sim.JUMP)
        run(match, 70)
        self.assertEqual(f.y, py)
        run(match, 20, sim.DOWN)  # holding Down ducks and stays on the platform
        self.assertEqual((f.y, f.state), (py, "duck"))
        run(match, C.DOUBLE_TAP_FRAMES + 2)
        run(match, 1, sim.DOWN)
        run(match, 3)
        run(match, 1, sim.DOWN)
        run(match, 40)
        self.assertEqual(f.y, C.GROUND_Y)


class Combat(unittest.TestCase):
    def test_punch_and_kick_damage_once(self):
        for button, name in ((sim.PUNCH, "punch"), (sim.KICK, "kick")):
            match = fighting_match()
            a, b = face_off(match)
            events = run(match, 60, button)  # held: must not repeat
            self.assertEqual(b.health, C.MAX_HEALTH - C.ATTACKS[name]["damage"])
            self.assertEqual(events.count("hit"), 1)

    def test_out_of_range_misses(self):
        match = fighting_match()
        a, b = face_off(match, 120)
        run(match, 40, sim.KICK)
        self.assertEqual(b.health, C.MAX_HEALTH)

    def test_block_stops_damage_but_not_in_the_air(self):
        match = fighting_match()
        a, b = face_off(match)
        run(match, 2, 0, sim.BLOCK)
        events = run(match, 40, sim.KICK, sim.BLOCK)
        self.assertEqual(b.health, C.MAX_HEALTH)
        self.assertIn("block", events)
        match = fighting_match()
        a, b = face_off(match)
        b.y, b.on_ground, b.state = C.GROUND_Y - 20.0, False, "jump"
        b.vy = -3.0
        run(match, 20, sim.KICK, sim.BLOCK)
        self.assertLess(b.health, C.MAX_HEALTH)

    def tap_string(self, buttons, gap=40, spacing=6, block_after_hit=False):
        """Tap the buttons in turn, every `spacing` frames. Returns the match
        and the names of the attacks that came out."""
        match = fighting_match()
        a, b = face_off(match, gap)
        names, hits = [], 0
        script = []
        for button in buttons:
            script += [button] + [0] * (spacing - 1)
        for mask in script + [0] * 80:
            guard = sim.BLOCK if block_after_hit and hits else 0
            match.step((mask, guard))
            events = [e[0] for e in match.events]
            names += [e for e in events if e in C.ATTACKS]
            hits += events.count("hit")
        return match, names

    def test_punch_punch_kick_is_a_roundhouse_that_all_lands(self):
        total = 2 * C.ATTACKS["punch"]["damage"] + C.ATTACKS["roundhouse"]["damage"]
        buttons = (sim.PUNCH, sim.PUNCH, sim.KICK)
        # Fast, medium and slow tapping, from close up to nearly out of reach,
        # against a victim who blocks the moment they are able to.
        for spacing in (3, 6, 9):
            for gap in (30, 40, 50, 60):
                match, names = self.tap_string(buttons, gap, spacing, block_after_hit=True)
                self.assertEqual(names, ["punch", "punch", "roundhouse"], (spacing, gap))
                self.assertEqual(match.fighters[1].health, C.MAX_HEALTH - total, (spacing, gap))

    def test_slow_or_short_strings_give_a_normal_kick(self):
        slow = C.COMBO_WINDOW + 30
        self.assertEqual(self.tap_string((sim.PUNCH, sim.PUNCH, sim.KICK), spacing=slow)[1],
                         ["punch", "punch", "kick"])
        self.assertEqual(self.tap_string((sim.PUNCH, sim.KICK))[1], ["punch", "kick"])

    def test_blocked_combo_does_nothing(self):
        match = fighting_match()
        a, b = face_off(match)
        run(match, 2, 0, sim.BLOCK)
        for button in (sim.PUNCH, sim.PUNCH, sim.KICK):
            run(match, 1, button, sim.BLOCK)
            run(match, 6, 0, sim.BLOCK)
        run(match, 60, 0, sim.BLOCK)
        self.assertEqual(b.health, C.MAX_HEALTH)

    def test_punches_come_out_quickly(self):
        match = fighting_match()
        events = []
        for frame in range(60):
            match.step((sim.PUNCH if frame % 4 == 0 else 0, 0))
            events += [e[0] for e in match.events]
        self.assertGreaterEqual(events.count("punch"), 4)  # 3 at the old speed

    def test_no_endless_lock_from_mashing(self):
        """However the buttons are mashed, the victim gets a chance to block
        after at most a three-hit combo."""
        rng = random.Random(5)
        for attempt in range(300):
            match = fighting_match()
            a, b = face_off(match, 32)
            combo = 0
            for frame in range(200):
                b.health = C.MAX_HEALTH
                b.x = min(max(b.x, a.x + 32), a.x + 40)  # keep them in reach
                mask = rng.choice((0, 0, sim.PUNCH, sim.PUNCH, sim.KICK, sim.DOWN,
                                   sim.DOWN | sim.KICK))
                before = b.state
                match.step((mask, 0))
                if any(e[0] == "hit" for e in match.events):
                    combo = combo + 1 if before == "hit" and b.timer == 0 and stunned else 1
                    self.assertLessEqual(combo, 3, (attempt, frame))
                    stunned = True
                elif b.state != "hit":
                    stunned = False

    def test_ducking_avoids_high_attacks_but_not_kicks(self):
        for name, hurts in (("punch", False), ("roundhouse", False),
                            ("kick", True), ("sweep", True)):
            match = fighting_match()
            a, b = face_off(match)
            run(match, 2, 0, sim.DOWN)
            a.state, a.timer, a.has_hit = name, 0, False
            run(match, 30, 0, sim.DOWN)
            self.assertEqual(b.health < C.MAX_HEALTH, hurts, name)

    def sweep(self, guard=0):
        match = fighting_match()
        a, b = face_off(match)
        run(match, 2, sim.DOWN, guard)
        events = run(match, 1, sim.DOWN | sim.KICK, guard)
        events += run(match, C.ATTACKS["sweep"]["startup"] + 1, sim.DOWN, guard)
        return match, a, b, events

    def test_sweep_knocks_down_and_protects_until_back_up(self):
        match, a, b, events = self.sweep()
        self.assertIn("sweep", events)
        health = C.MAX_HEALTH - C.ATTACKS["sweep"]["damage"]
        self.assertEqual((b.state, b.health), ("down", health))
        seen = []
        while b.state in ("down", "getup"):
            # Every kind of hitbox, every frame, right on top of them.
            for name in C.ATTACKS:
                a.state, a.timer, a.has_hit = name, C.ATTACKS[name]["startup"], False
                a.x = b.x - 40 * a.facing
                match._resolve_hits()
                self.assertEqual(b.health, health, (b.state, name))
            a.state = "idle"
            seen.append(b.state)
            match.step((0, sim.PUNCH))  # and they cannot act while down
        self.assertIn("getup", seen)
        self.assertGreaterEqual(len(seen), C.KNOCKDOWN_FRAMES + C.GETUP_FRAMES - 10)
        self.assertEqual(b.state, "idle")
        # A grace period after getting up: no being knocked straight back down.
        self.assertGreaterEqual(b.safe, C.GRACE_FRAMES - 2)
        a.x = b.x - 40
        run(match, 20, sim.PUNCH)
        self.assertEqual(b.health, health)
        run(match, b.safe + 1)
        a.x = b.x - 40
        run(match, 20, sim.PUNCH)
        self.assertLess(b.health, health)

    def test_sweep_can_be_blocked_or_jumped(self):
        match, a, b, events = self.sweep(sim.BLOCK)
        self.assertEqual((b.health, b.state), (C.MAX_HEALTH, "blockstun"))
        match = fighting_match()
        a, b = face_off(match)
        run(match, 1, 0, sim.JUMP)
        run(match, 1, sim.DOWN | sim.KICK)
        run(match, 25, sim.DOWN)
        self.assertEqual(b.health, C.MAX_HEALTH)

    RUN = sim.RIGHT | sim.SPRINT

    def run_and_press(self, button, hold, gap=120):
        """Sprint, then hold the button for `hold` frames while still running."""
        match = fighting_match()
        a, b = match.fighters
        a.x, b.x = 150.0, 150.0 + gap
        run(match, 3, self.RUN)
        b.x = a.x + gap
        events = run(match, hold, self.RUN | button)
        events += run(match, max(0, C.HOLD_FRAMES + 2 - hold), self.RUN)
        events += run(match, 60)
        return match, a, b, events

    def test_holding_a_hit_while_running_leaps(self):
        for button, name in ((sim.PUNCH, "jump_punch"), (sim.KICK, "flying_kick")):
            for gap in (60, 140, 260, 380, 460):
                match, a, b, events = self.run_and_press(button, 30, gap)
                self.assertEqual(events.count(name), 1, (name, gap))
                self.assertLessEqual(b.health, C.MAX_HEALTH - C.ATTACKS[name]["damage"],
                                     (name, gap))
                self.assertIn("smash", events)
                self.assertEqual((a.state, a.on_ground), ("idle", True))

    def test_farther_leaps_hit_harder(self):
        for button, name in ((sim.PUNCH, "jump_punch"), (sim.KICK, "flying_kick")):
            attack = C.ATTACKS[name]
            damage = []
            for target in (100, 200, 300, 400, 470, 540):
                match = fighting_match()
                a, b = match.fighters
                a.x, b.x = 15.0, 625.0
                run(match, 3, self.RUN)
                b.x = float(target)
                run(match, C.HOLD_FRAMES + 1, self.RUN | button)
                run(match, 120)
                damage.append(C.MAX_HEALTH - b.health)
                self.assertEqual((a.state, a.on_ground), ("idle", True), (name, target))
            self.assertEqual(damage, sorted(damage), name)
            self.assertLess(damage[0], damage[2])
            self.assertGreaterEqual(damage[0], attack["damage"], name)
            self.assertEqual(damage[-1], attack["far_damage"], name)

    def leap(self, button=sim.KICK, start=(15.0, C.GROUND_Y), target=625.0, dive_at=None):
        """Leap from start; returns (match, attacker, defender, events, path)."""
        match = fighting_match()
        a, b = match.fighters
        a.x, a.y = start
        b.x = target
        run(match, 3, self.RUN)
        a.x, b.x = start[0], target
        events = run(match, C.HOLD_FRAMES + 1, self.RUN | button)
        path = []
        for frame in range(150):
            down = sim.DOWN if dive_at is not None and frame >= dive_at else 0
            events += run(match, 1, down)
            if a.state in sim.LEAPS:
                path.append((a.x, a.y))
        return match, a, b, events, path

    def test_leaps_fly_at_most_three_quarters_of_the_stage(self):
        for button in (sim.PUNCH, sim.KICK):
            match, a, b, events, path = self.leap(button, target=630.0)
            flown = path[-1][0] - path[0][0]
            self.assertLessEqual(flown, C.WIDTH * 3 / 4 + 10)
            self.assertGreater(flown, C.WIDTH * 0.6)
            self.assertEqual(b.health, C.MAX_HEALTH)  # out of reach
            # Slight gravity: the flight sinks a little after it rises.
            top = min(y for _, y in path)
            later = path[len(path) * 3 // 4][1]
            self.assertGreater(later, top + 5)
            self.assertLess(later, C.GROUND_Y)

    def test_down_during_a_leap_dives(self):
        _, _, _, _, level = self.leap(target=630.0)
        _, a, _, _, dived = self.leap(target=630.0, dive_at=4)
        self.assertLess(len(dived), len(level) / 2)
        self.assertTrue(a.on_ground)
        # A single tap is enough.
        match = fighting_match()
        f = match.fighters[0]
        f.x = 100.0
        run(match, 3, self.RUN)
        run(match, C.HOLD_FRAMES + 1, self.RUN | sim.KICK)
        run(match, 2)
        run(match, 1, sim.DOWN)
        self.assertTrue(f.diving)

    def gravity_hit(self, button, dive=True):
        """Leap off the high middle platform of the rooftops at someone below."""
        px, py, width = LEVEL0_TOP
        return self.leap(button, start=(px + 20.0, float(py)), target=px + 190.0,
                         dive_at=3 if dive else None)

    def test_gravity_hits_from_a_platform_at_someone_lower(self):
        for button, name in ((sim.PUNCH, "gravity_punch"), (sim.KICK, "gravity_kick")):
            match, a, b, events, _ = self.gravity_hit(button)
            self.assertIn(name, events)
            self.assertTrue(b.gravity_flash)
            leap = C.AIR_ATTACKS["punch" if button == sim.PUNCH else "kick"]
            plain = C.ATTACKS[leap]["far_damage"]
            self.assertGreater(C.MAX_HEALTH - b.health, C.ATTACKS[leap]["damage"] +
                               round((C.GROUND_Y - LEVEL0_TOP[1]) * 0.1) - 1)
            self.assertLess(C.MAX_HEALTH - b.health, plain + 20)

    def test_leaps_from_the_ground_are_not_gravity_hits(self):
        match, a, b, events, _ = self.leap(sim.KICK, target=300.0)
        self.assertLess(b.health, C.MAX_HEALTH)
        self.assertFalse(set(events) & {"gravity_punch", "gravity_kick"})
        self.assertFalse(b.gravity_flash)

    def test_leaping_away_from_the_opponent_is_a_short_hop_that_lands(self):
        match = fighting_match()
        a, b = match.fighters
        a.x, b.x = 300.0, 100.0
        run(match, 3, self.RUN)
        run(match, C.HOLD_FRAMES + 1, self.RUN | sim.KICK)
        start = a.x
        run(match, 120)
        self.assertEqual((a.state, b.health), ("idle", C.MAX_HEALTH))
        self.assertLess(a.x - start, C.LEAP_MIN_FLIGHT + 150)

    def test_tapping_while_running_gives_the_normal_attack(self):
        for button, name in ((sim.PUNCH, "punch"), (sim.KICK, "kick")):
            match, a, b, events = self.run_and_press(button, 3)
            self.assertIn(name, events)
            self.assertNotIn(C.AIR_ATTACKS[name], events)
            self.assertEqual(a.air_cooldown, 0)

    def test_standing_and_holding_never_leaps(self):
        match = fighting_match()
        events = run(match, 40, sim.KICK)
        self.assertEqual([e for e in events if e in C.ATTACKS], ["kick"])

    def test_five_second_cooldown_shared_by_both(self):
        match = fighting_match()
        a, b = match.fighters
        a.x, b.x = 100.0, 600.0
        run(match, 3, self.RUN)
        run(match, C.HOLD_FRAMES + 2, self.RUN | sim.PUNCH)
        self.assertEqual(a.state, "jump_punch")
        self.assertGreater(a.air_cooldown, 5 * C.FPS - 5)
        run(match, 120)  # the long flight and the landing
        a.x = 100.0
        run(match, 3, self.RUN)
        events = run(match, 20, self.RUN | sim.KICK)
        self.assertEqual([e for e in events if e in C.ATTACKS], ["kick"])
        run(match, a.air_cooldown)
        self.assertEqual(a.air_cooldown, 0)

    def test_victim_can_block_after_a_leaping_hit(self):
        """Mashing punch on landing must not be a guaranteed follow-up."""
        for button in (sim.PUNCH, sim.KICK):
            for gap in range(50, 460, 7):
                match = fighting_match()
                a, b = match.fighters
                a.x, b.x = 150.0, 150.0 + gap
                run(match, 3, self.RUN)
                b.x = a.x + gap
                hits, free_since_hit = 0, False
                for frame in range(100):
                    mask = self.RUN | button if frame <= C.HOLD_FRAMES else \
                        (sim.PUNCH if frame % 2 else 0)
                    before = b.health
                    match.step((mask, 0))
                    if hits == 1 and b.state not in ("hit",):
                        free_since_hit = True
                    if b.health < before:
                        hits += 1
                        if hits == 2:
                            self.assertTrue(free_since_hit, (button, gap))
                            break

    def test_heavy_hits_flash_the_victim_and_blocked_ones_do_not(self):
        for guard, flashes in ((0, True), (sim.BLOCK, False)):
            match = fighting_match()
            a, b = face_off(match)
            run(match, 2, 0, guard)
            a.state, a.timer, a.has_hit = "roundhouse", 0, False
            events = run(match, C.ATTACKS["roundhouse"]["startup"] + 1, 0, guard)
            self.assertEqual((b.flash > 0, "smash" in events), (flashes, flashes))
        match = fighting_match()
        a, b = face_off(match)
        events = run(match, 20, sim.PUNCH)
        self.assertEqual((b.flash, "smash" in events), (0, False))

    def test_simultaneous_hits_trade(self):
        match = fighting_match()
        a, b = face_off(match)
        run(match, 30, sim.PUNCH, sim.PUNCH)
        self.assertEqual(a.health, b.health)
        self.assertLess(a.health, C.MAX_HEALTH)


ISLAND = 2


class Island(unittest.TestCase):
    def walk_off(self, match, player=0, frames=200):
        f = match.fighters[player]
        mask = sim.LEFT if player == 0 else sim.RIGHT
        events = []
        for _ in range(frames):
            inputs = (mask, 0) if player == 0 else (0, mask)
            events += run(match, 1, *inputs)
            if "splash" in events:
                break
        return f, events

    def test_walking_off_the_edge_falls_in_the_sea(self):
        match = fighting_match(ISLAND)
        f, events = self.walk_off(match)
        self.assertIn("splash", events)
        self.assertIn("ring_out", events)
        self.assertEqual(f.health, C.MAX_HEALTH - C.RING_OUT_DAMAGE)
        self.assertEqual((f.x, f.y, f.state), (sim.LEVELS[ISLAND]["spawns"][0],
                                               float(C.RESPAWN_Y), "fall"))
        run(match, 60)
        self.assertEqual((f.y, f.on_ground), (C.GROUND_Y, True))

    def test_standing_on_the_edge_is_fine(self):
        match = fighting_match(ISLAND)
        f = match.fighters[0]
        left, right = match.ground
        f.x = left + 2.0
        run(match, 60)
        self.assertEqual((f.y, f.on_ground), (C.GROUND_Y, True))

    def test_no_damage_until_safe_again(self):
        match = fighting_match(ISLAND)
        a, b = match.fighters
        b, _ = self.walk_off(match, player=1)
        self.assertGreater(b.safe, 0)
        run(match, 40)  # landed on the island
        health = b.health
        a.x = b.x - 40
        a.facing = 1
        a.state, a.timer, a.has_hit = "kick", C.ATTACKS["kick"]["startup"], False
        match._resolve_hits()
        self.assertEqual(b.health, health)
        run(match, b.safe + 1)
        a.x = b.x - 40
        a.state, a.timer, a.has_hit = "kick", C.ATTACKS["kick"]["startup"], False
        match._resolve_hits()
        self.assertLess(b.health, health)

    def test_a_fall_can_knock_out_and_win_the_round(self):
        match = fighting_match(ISLAND, rounds_to_win=1)
        f = match.fighters[0]
        f.health = C.RING_OUT_DAMAGE
        f, events = self.walk_off(match)
        self.assertIn("ko", events)
        self.assertEqual(f.state, "ko")
        run(match, C.ROUND_OVER_FRAMES + 5)
        self.assertEqual((match.phase, match.winner), ("match_over", 1))

    def test_the_island_sides_are_solid_below_the_floor(self):
        match = fighting_match(ISLAND)
        f = match.fighters[0]
        left, _ = match.ground
        f.x, f.y, f.on_ground = left - 30.0, C.GROUND_Y + 10.0, False
        run(match, 4, sim.RIGHT)
        self.assertLessEqual(f.x, left - C.BODY_W / 2)

    def test_knocked_off_by_a_hit(self):
        match = fighting_match(ISLAND)
        a, b = match.fighters
        right = match.ground[1]
        b.x, a.x = right - 5.0, right - 50.0
        events = run(match, 1, sim.KICK) + run(match, 120)
        self.assertIn("splash", events)
        self.assertEqual(b.health, C.MAX_HEALTH - C.ATTACKS["kick"]["damage"]
                         - C.RING_OUT_DAMAGE)

    def test_practice_player_falls_for_free_and_dummy_comes_back(self):
        match = sim.Match(ISLAND, practice=True)
        f, events = self.walk_off(match)
        self.assertIn("splash", events)
        self.assertEqual(f.health, C.MAX_HEALTH)
        dummy = match.fighters[1]
        dummy.health = 5
        dummy.x = match.ground[1] + 20.0  # dummies take no input: put it over the sea
        events = run(match, 80)
        self.assertIn("splash", events)
        self.assertEqual(dummy.state, "ko")
        run(match, C.RESPAWN_FRAMES + 2)
        self.assertEqual((dummy.state, dummy.health), ("idle", C.MAX_HEALTH))

    def test_walled_stages_are_unchanged(self):
        for level in (0, 1):
            match = fighting_match(level)
            f = match.fighters[0]
            run(match, 300, sim.LEFT)
            self.assertEqual((f.x, f.y), (C.BODY_W / 2, C.GROUND_Y))

    def test_snapshot_carries_the_protection(self):
        match = fighting_match(ISLAND)
        match.fighters[0].safe = 33
        copy = sim.Match(ISLAND)
        copy.apply_snapshot(json.loads(json.dumps(match.snapshot())))
        self.assertEqual(copy.fighters[0].safe, 33)


class NewMoves(unittest.TestCase):
    def test_space_jumps_and_up_does_not(self):
        match = fighting_match()
        f = match.fighters[0]
        run(match, 10, sim.UP)
        self.assertEqual((f.y, f.state), (C.GROUND_Y, "guard_up"))
        run(match, 1, sim.JUMP)
        run(match, 3)
        self.assertLess(f.y, C.GROUND_Y)

    def test_uppercut_launches_into_the_air(self):
        match = fighting_match()
        a, b = face_off(match, 40)
        events = run(match, 1, sim.UP | sim.PUNCH) + run(match, 10, sim.UP)
        self.assertIn("uppercut", events)
        self.assertEqual(b.health, C.MAX_HEALTH - C.ATTACKS["uppercut"]["damage"])
        self.assertLess(b.y, C.GROUND_Y - 30)

    def dive_on(self, match, guard=0, b_air=False):
        a, b = match.fighters
        a.x, b.x = 222.0, 234.0  # between the platforms
        if b_air:
            b.y, b.on_ground, b.state, b.vy = C.GROUND_Y - 60.0, False, "fall", 0.0
        a.y, a.on_ground, a.state, a.vy = C.GROUND_Y - 170.0, False, "fall", 0.0
        events = run(match, 1, sim.DOWN | sim.PUNCH, guard)
        events += run(match, 30, 0, guard)
        return a, b, events

    def test_dive_bomb_knocks_down_and_ordinary_block_cannot_stop_it(self):
        for guard in (0, sim.BLOCK):
            match = fighting_match()
            a, b, events = self.dive_on(match, guard)
            self.assertIn("dive_bomb", events)
            self.assertEqual(b.health, C.MAX_HEALTH - C.ATTACKS["dive_bomb"]["damage"], guard)
            self.assertIn(b.state, ("down", "getup"))

    def test_dive_bomb_slams_an_airborne_fighter_to_the_floor(self):
        match = fighting_match()
        a, b, events = self.dive_on(match, b_air=True)
        self.assertEqual((b.state, b.on_ground), ("down", True))

    def test_high_guard_stops_attacks_from_above(self):
        match = fighting_match()
        run(match, 2, 0, sim.UP)
        a, b, events = self.dive_on(match, guard=sim.UP)
        self.assertEqual(b.health, C.MAX_HEALTH)
        self.assertIn("block", events)

    def test_getting_up_gives_a_grace_period(self):
        match = fighting_match()
        a, b, _ = self.dive_on(match)
        while b.state != "idle":
            run(match, 1)
        self.assertGreater(b.safe, 0)

    def attack_into(self, match, block_frames, button=sim.PUNCH):
        """B presses Block block_frames before A's punch lands (A punches now)."""
        a, b = face_off(match)
        startup = C.ATTACKS["punch"]["startup"]
        events = []
        for frame in range(startup + 4):
            press_at = startup - block_frames
            guard = sim.BLOCK if frame >= press_at else 0
            events += run(match, 1, button if frame == 0 else 0, guard)
        return a, b, events

    def test_perfect_block_parries(self):
        match = fighting_match()
        a, b, events = self.attack_into(match, 3)
        self.assertIn("parry", events)
        self.assertEqual((b.health, b.streak), (C.MAX_HEALTH, 1))
        self.assertEqual(b.state, "block")  # no blockstun at all

    def test_late_block_is_only_a_block(self):
        match = fighting_match()
        run(match, 20, 0, sim.BLOCK)
        a, b = face_off(match)
        events = run(match, 1, sim.PUNCH, sim.BLOCK) + run(match, 8, 0, sim.BLOCK)
        self.assertIn("block", events)
        self.assertNotIn("parry", events)
        self.assertEqual(b.streak, 0)

    def test_three_parries_in_a_row_counter(self):
        match = fighting_match()
        a, b = match.fighters
        for n in range(C.PARRY_STREAK):
            run(match, 30)  # let both recover
            a, b, events = self.attack_into(match, 2)
            self.assertIn("parry", events, n)
        self.assertIn("counter", events)
        self.assertEqual((a.state, b.streak), ("stagger", 0))
        # The countered attacker is open: a push lands for sure.
        b.facing = -1
        hit = run(match, 1, 0, sim.PUSH) + run(match, 10)
        self.assertIn("shove", hit)

    def test_streak_runs_out(self):
        match = fighting_match()
        a, b, events = self.attack_into(match, 2)
        self.assertEqual(b.streak, 1)
        run(match, C.PARRY_RESET + 1)
        self.assertEqual(b.streak, 0)

    def test_push_shoves_back_through_a_block(self):
        match = fighting_match()
        run(match, 20, 0, sim.BLOCK)
        a, b = face_off(match)
        start = b.x
        events = run(match, 1, sim.PUSH, sim.BLOCK) + run(match, 30, 0, sim.BLOCK)
        self.assertIn("shove", events)
        self.assertGreater(b.x - start, 25)
        self.assertEqual(b.health, C.MAX_HEALTH - C.ATTACKS["push"]["damage"])

    def grab(self, match):
        a, b = face_off(match, 34)
        events = run(match, 1, sim.GRAB) + run(match, 8, sim.GRAB)
        return a, b, events

    def test_grab_holds_while_the_button_is_held(self):
        match = fighting_match()
        a, b, events = self.grab(match)
        self.assertIn("grab", events)
        self.assertEqual((a.state, b.state), ("holding", "held"))
        run(match, 60, sim.GRAB | sim.LEFT, sim.RIGHT | sim.PUNCH)
        self.assertEqual((a.state, b.state), ("holding", "held"))
        self.assertAlmostEqual(abs(b.x - a.x), 32, delta=1)
        run(match, 1)  # let go of the button
        self.assertEqual((a.state, b.state), ("idle", "idle"))

    def test_hold_ends_by_itself(self):
        match = fighting_match()
        a, b, _ = self.grab(match)
        run(match, C.HOLD_MAX + 2, sim.GRAB)
        self.assertNotEqual(b.state, "held")

    def test_mashing_push_breaks_free_and_shoves_the_grabber(self):
        match = fighting_match()
        a, b, _ = self.grab(match)
        events = []
        for _ in range(C.BREAK_PRESSES):
            events += run(match, 1, sim.GRAB, sim.PUSH) + run(match, 1, sim.GRAB)
        self.assertIn("break", events)
        self.assertEqual((a.state, b.state), ("stagger", "idle"))
        start = a.x
        run(match, 20)
        self.assertGreater(abs(a.x - start), 15)

    def test_throw_from_a_hold(self):
        match = fighting_match()
        a, b, _ = self.grab(match)
        events = run(match, 1, sim.GRAB | sim.KICK) + run(match, 40)
        self.assertIn("throw", events)
        self.assertEqual(b.health, C.MAX_HEALTH - C.THROW_DAMAGE)
        self.assertIn(b.state, ("down", "getup"))

    def test_cannot_grab_someone_in_the_air(self):
        match = fighting_match()
        a, b = face_off(match, 34)
        run(match, 1, 0, sim.JUMP)
        run(match, 2, 0)
        run(match, 8, sim.GRAB)
        self.assertNotEqual(b.state, "held")

    def test_new_moves_draw(self):
        pygame.init()
        sprite_set = __import__("game.sprites", fromlist=["SpriteSet"]).SpriteSet()
        canvas = pygame.Surface((C.WIDTH, C.HEIGHT))
        view = render.MatchView(sprite_set)
        match = fighting_match()
        a, b = match.fighters
        for state in ("guard_up", "uppercut", "push", "dive_bomb", "stagger", "grab",
                      "holding", "held", "throw"):
            a.state, a.timer = state, 6
            b.streak = 2
            view.add_events([("parry", 300, 250), ("counter", 300, 250), ("shove", 300, 250),
                             ("break", 300, 250), ("throw", 300, 250), ("block", 300, 250)])
            view.update(match)
            view.draw(canvas, match, ["A", "B"])


class Rounds(unittest.TestCase):
    def test_knockouts_win_the_match(self):
        match = fighting_match(rounds_to_win=2)
        for expected in (1, 2):
            while match.phase != "fight":
                match.step((0, 0))
            a, b = face_off(match)
            b.health = 1
            events = run(match, 20, sim.PUNCH)
            self.assertIn("ko", events)
            self.assertEqual(a.wins, expected)
            run(match, C.ROUND_OVER_FRAMES)
        self.assertEqual((match.phase, match.winner), ("match_over", 0))

    def test_practice_dummy_stands_still_and_respawns(self):
        match = sim.Match(0, practice=True)
        self.assertEqual(match.phase, "fight")
        dummy = match.fighters[1]
        start = dummy.x
        run(match, 600)
        self.assertEqual((dummy.x, dummy.state), (start, "idle"))
        for _ in range(3):  # respawns every time
            a, b = face_off(match)
            b.health = 1
            self.assertIn("ko", run(match, 20, sim.PUNCH))
            run(match, C.RESPAWN_FRAMES)
            self.assertEqual((b.health, b.state, b.x), (C.MAX_HEALTH, "idle", start))
            self.assertEqual((match.phase, match.winner, a.wins), ("fight", None, 0))
            run(match, 1)  # release punch before the next press

    def test_time_up(self):
        match = fighting_match(round_seconds=60)
        match.fighters[0].health = 40
        run(match, 60 * C.FPS)
        self.assertEqual((match.phase, match.round_winner), ("round_over", 1))
        match = fighting_match(round_seconds=60)
        run(match, 60 * C.FPS)
        self.assertEqual([f.wins for f in match.fighters], [0, 0])

    def test_snapshot_round_trip_and_bad_data(self):
        match = fighting_match(1)
        run(match, 15, sim.RIGHT, sim.KICK)
        copy = sim.Match()
        copy.apply_snapshot(json.loads(json.dumps(match.snapshot())))
        self.assertEqual(copy.snapshot()["fighters"], match.snapshot()["fighters"])
        bad = match.snapshot()
        bad["fighters"][0][6] = "nonsense"
        with self.assertRaises(ValueError):
            copy.apply_snapshot(bad)


class Files(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def test_bad_settings_fall_back(self):
        path = os.path.join(self.folder, "settings.json")
        for content in ("{nonsense", "[]", '{"music_volume": 99, "keys": [1, 2]}'):
            with open(path, "w") as handle:
                handle.write(content)
            with self.assertLogs(level="WARNING") if content[:2] != '{"' else _quiet():
                self.assertEqual(settings.load(path), settings.defaults())

    def test_new_keys_replace_untouched_old_ones_only(self):
        path = os.path.join(self.folder, "settings.json")
        for old in settings.OLD_DEFAULT_KEYS:
            with open(path, "w") as handle:
                json.dump({"keys": old}, handle)
            keys = settings.load(path)["keys"][0]
            self.assertEqual((keys["punch"], keys["kick"], keys["block"], keys["jump"],
                              keys["up"], keys["push"], keys["grab"]),
                             ("p", "k", "left alt", "space", "w", "j", "i"))
        custom = [dict(old[0], punch="u"), old[1]]
        with open(path, "w") as handle:
            json.dump({"keys": custom}, handle)
        self.assertEqual(settings.load(path)["keys"][0]["punch"], "u")

    def test_default_keys_exist_and_never_clash(self):
        pygame.init()
        names = [n for player in settings.DEFAULT_KEYS for n in player.values()]
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertEqual(pygame.key.name(pygame.key.key_code(name)), name)

    def test_music_import_only_takes_music(self):
        source = os.path.join(self.folder, "src")
        target = os.path.join(self.folder, "music")
        os.mkdir(source)
        for name in ("song.wav", "notes.txt"):
            open(os.path.join(source, name), "wb").close()
        added = audio.import_files([os.path.join(source, n) for n in os.listdir(source)], target)
        self.assertEqual((added, audio.list_tracks(target)), (["song.wav"], ["song.wav"]))


class _quiet:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Network(unittest.TestCase):
    def test_garbage_closes_the_connection(self):
        server = net.HostServer(port=0, discovery_port=0)
        self.addCleanup(server.close)
        connector = net.Connector("127.0.0.1", server.port)
        host = _wait(server.accept)
        client = _wait(lambda: connector.connection)
        self.addCleanup(host.close)
        self.addCleanup(client.close)
        client.sock.send(b"x" * (net.MAX_LINE + 10))
        _wait(lambda: host.poll() is not None and host.closed)

    def test_discovery_finds_a_host_and_the_port_can_be_reused(self):
        server = net.HostServer(port=0, discovery_port=50799)
        finder = net.Finder(discovery_port=50799)
        self.addCleanup(finder.close)
        found = _wait(lambda: server.answer_discovery() or finder.poll())
        self.assertEqual(found[0][1], server.port)
        connector = net.Connector("127.0.0.1", server.port)
        host = _wait(server.accept)
        client = _wait(lambda: connector.connection)
        port = server.port
        for thing in (host, client, server):  # host side closes first
            thing.close()
        net.HostServer(port=port, discovery_port=50799).close()

    def test_public_addresses_are_refused(self):
        self.assertFalse(net.is_lan_address("8.8.8.8"))
        self.assertTrue(net.is_lan_address("192.168.1.20"))


def _wait(check, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(0.005)
    raise AssertionError("timed out")


class Screens(unittest.TestCase):
    """Drives the real screens with a dummy display, including a LAN game
    between two App objects over this PC's loopback address."""

    @classmethod
    def setUpClass(cls):
        cls._save = settings.save
        settings.save = lambda *a, **k: None  # never touch the real settings
        cls._scenes, cls._callouts = C.SCENES_DIR, C.CALLOUTS_DIR
        temp = tempfile.mkdtemp()  # never the real voice folders
        C.SCENES_DIR = os.path.join(temp, "scenes")
        C.CALLOUTS_DIR = os.path.join(temp, "callouts")

    @classmethod
    def tearDownClass(cls):
        settings.save = cls._save
        shutil.rmtree(os.path.dirname(C.SCENES_DIR), ignore_errors=True)
        C.SCENES_DIR, C.CALLOUTS_DIR = cls._scenes, cls._callouts

    def make_app(self):
        options = settings.defaults()
        options["fullscreen"] = False
        options["rounds_to_win"] = 1
        return App(options)

    def key(self, app, code, unicode=""):
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=code, unicode=unicode, mod=0, scancode=0))

    def test_every_menu_draws(self):
        app = self.make_app()
        for scene in (menus.MainMenu(app), menus.StageSelect(app, lambda i: None),
                      menus.SettingsScreen(app), menus.SettingsScreen(app, category="AUDIO"),
                      menus.SettingsScreen(app, category="MATCH RULES"), menus.ControlsScreen(app),
                      menus.Notice(app, "X"), fight.LocalFight(app, 1),
                      fight.PracticeFight(app, 0), fight.PracticeFight(app, 2),
                      fight.LocalFight(app, 2)):
            app.go(scene)
            app.frame()

    def test_only_heavy_hits_bring_lightning_and_a_rumble(self):
        app = self.make_app()
        match = sim.Match(0, practice=True)
        view = render.MatchView(app.sprites)

        def light():  # the sky in the corner of the screen
            view.draw(app.canvas, match)
            return sum(app.canvas.get_at((320, 100))[:3])

        dark = light()
        view.add_events([("hit", 300, 260)])
        self.assertEqual((light(), view.quake), (dark, 0))
        view.add_events([("hit", 300, 260), ("smash", 300, 260)])
        self.assertGreater(light(), dark + 100)
        moved = set()
        for _ in range(render.QUAKE_FRAMES):
            moved.add(view.offset())
            view.update(match)
        self.assertGreater(len({y for _, y in moved}), 3)  # shakes up and down too
        self.assertLessEqual(max(abs(v) for pair in moved for v in pair), render.QUAKE_PIXELS)
        self.assertEqual((light(), view.offset()), (dark, (0, 0)))

    def test_ctrl_shift_q_force_quits_from_anywhere(self):
        app = self.make_app()
        for scene in (menus.ControlsScreen(app), fight.PracticeFight(app, 0)):
            app.go(scene)
            if isinstance(scene, menus.ControlsScreen):
                scene.waiting = (0, "punch")  # even while waiting for a key
            app.running = True
            app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, unicode="q",
                                          mod=pygame.KMOD_LCTRL | pygame.KMOD_LSHIFT,
                                          scancode=0))
            self.assertFalse(app.running)
        app.running = True
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, unicode="q",
                                      mod=pygame.KMOD_LSHIFT, scancode=0))
        self.assertTrue(app.running)

    def test_rebinding_swaps_a_used_key(self):
        app = self.make_app()
        screen = menus.ControlsScreen(app)
        screen.waiting = (0, "punch")
        screen.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_k))
        keys = app.options["keys"][0]
        self.assertEqual((keys["punch"], keys["kick"]), ("k", "p"))

    def test_second_local_player_is_switched_off(self):
        app = self.make_app()
        labels = [item.text() for item in menus.MainMenu(app).items.items]
        self.assertNotIn("LOCAL VERSUS", labels)
        screen = menus.ControlsScreen(app)
        app.go(screen)
        self.assertFalse(any(item.text().startswith("P2") for item in screen.items.items))
        scene = fight.LocalFight(app, 0)
        app.go(scene)
        codes = {pygame.K_j, pygame.K_LEFT, pygame.K_COMMA}
        app.tapped.update(codes)
        self.assertEqual(scene.local_input(1), 0)

    @mock.patch.object(C, "LOCAL_PLAYERS", 2)
    def test_controls_can_be_changed_by_mouse_for_either_player(self):
        app = self.make_app()
        screen = menus.ControlsScreen(app)
        app.go(screen)
        wanted = next(i for i, item in enumerate(screen.items.items)
                      if item.text().startswith("P2 Punch"))
        view = app.viewport()

        def click():
            x, y = screen.items.rect(wanted).center
            pos = (view.x + x * view.w / C.WIDTH, view.y + y * view.h / C.HEIGHT)
            app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))
        # The wheel: turn it to the line (keyboard), then a click on it picks it.
        screen.items.index = wanted
        for _ in range(40):
            screen.draw(app.canvas)  # the wheel settles
        click()
        self.assertEqual(screen.waiting, (1, "punch"))
        self.key(app, pygame.K_o, "o")
        self.assertEqual(app.options["keys"][1]["punch"], "o")

    def test_both_volumes_can_be_changed(self):
        app = self.make_app()
        screen = menus.SettingsScreen(app, category="AUDIO")
        app.go(screen)
        for name, key in (("Music volume", "music_volume"), ("Gameplay volume", "sfx_volume")):
            screen.items.index = next(i for i, item in enumerate(screen.items.items)
                                      if item.text().startswith(name))
            before = app.options[key]
            self.key(app, pygame.K_LEFT)
            self.assertEqual(app.options[key], before - 1)
        for sound in app.audio.sounds.values():
            self.assertAlmostEqual(sound.get_volume(), 0.6, delta=0.02)

    def test_settings_open_during_a_fight_and_return_to_it(self):
        for make in (fight.LocalFight, fight.PracticeFight):
            app = self.make_app()
            app.go(make(app, 0))
            scene = app.scene
            for _ in range(5):
                app.scene.update()
            self.key(app, pygame.K_ESCAPE)
            scene.pause_menu.index = [i.text() for i in scene.pause_menu.items].index("Settings")
            self.key(app, pygame.K_RETURN)
            self.assertIsInstance(scene.overlay, menus.SettingsScreen)
            frozen = scene.match.snapshot()["fighters"]
            # into Controls, rebind player 1 punch, and back out twice
            page = scene.overlay
            page.items.index = [i.text() for i in page.items.items].index("CONTROLS  >")
            self.key(app, pygame.K_RETURN)  # the controls: a long list, so its own page
            self.assertIsInstance(scene.overlay, menus.ControlsScreen)
            scene.overlay.waiting = (0, "punch")
            self.key(app, pygame.K_o, "o")
            app.frame()
            self.key(app, pygame.K_ESCAPE)
            self.assertIsInstance(scene.overlay, menus.SettingsScreen)
            app.frame()
            self.key(app, pygame.K_ESCAPE)
            self.assertIsNone(scene.overlay)
            self.assertIs(app.scene, scene)
            self.assertTrue(scene.paused)
            self.assertEqual(scene.match.snapshot()["fighters"], frozen)
            self.assertEqual(app.options["keys"][0]["punch"], "o")

    def lan(self, mode="match", clients=2, size=3, discovery=0):
        """A host room on this PC and some guests joined over loopback."""
        host_app = self.make_app()
        guests = [self.make_app() for _ in range(clients)]
        server = net.HostServer(port=0, discovery_port=discovery)
        lobby_scene = lobby.RoomLobby(host_app, mode, server)
        host_app.go(lobby_scene)
        lobby_scene.room.set_size(size)

        def frames(n=1):
            for _ in range(n):
                host_app.scene.update()
                for guest in guests:
                    guest.scene.update()
                time.sleep(0.001)

        for guest in guests:
            join = lobby.JoinScreen(guest)
            guest.go(join)
            join.connect("127.0.0.1", server.port)
            _wait(lambda: frames() or not isinstance(guest.scene, lobby.JoinScreen)
                  or (join.status and not join.busy))
        return host_app, guests, lobby_scene, frames

    def test_lan_room_with_a_fighter_and_a_spectator(self):
        host_app, (a_app, b_app), lobby_scene, frames = self.lan()
        self.assertIsInstance(a_app.scene, lobby.ClientRoom)
        self.assertIsInstance(b_app.scene, lobby.ClientRoom)
        _wait(lambda: frames() or len(b_app.scene.roster) == 3)
        self.assertEqual([r[1] for r in b_app.scene.roster],
                         ["will fight", "will fight", "watching"])
        lobby_scene.start()
        _wait(lambda: frames() or isinstance(a_app.scene, fight.ClientFight)
              and isinstance(b_app.scene, fight.ClientFight))
        host, a, b = host_app.scene, a_app.scene, b_app.scene
        frames(C.INTRO_FRAMES + 5)
        self.assertEqual((a.you, b.you), (1, None))  # B watches
        self.assertEqual(b.labels(), ["HOST", "PLAYER 2"])
        self.assertIsNotNone(host.match.backdrop)
        self.assertEqual(b.match.backdrop, host.match.backdrop)

        # The red flash and air cooldown reach everyone.
        host.match.fighters[1].flash = 20
        host.match.fighters[0].air_cooldown = 200
        frames(3)
        time.sleep(0.02)
        frames(1)
        for guest in (a, b):
            self.assertGreater(guest.match.fighters[1].flash, 0)
            self.assertGreater(guest.match.fighters[0].air_cooldown, 150)

        # A dash from the fighting guest travels over the network.
        for mask in (sim.LEFT, 0, sim.LEFT):
            a.local_input = lambda player, mask=mask: mask
            for _ in range(3):
                frames()
                time.sleep(0.01)
        a.local_input = lambda player: 0
        frames(5)
        self.assertEqual((host.match.fighters[1].dashes, b.match.fighters[1].dashes), (1, 1))

        # The spectator's keys do nothing.
        frames(30)  # let the dash finish
        b.local_input = lambda player: sim.PUNCH | sim.RIGHT
        before = [f.x for f in host.match.fighters]
        frames(10)
        self.assertEqual([f.state for f in host.match.fighters], ["idle", "idle"])
        self.assertEqual([f.x for f in host.match.fighters], before)

        # Opening settings mid-fight keeps everything going.
        for scene in (host, a):
            scene.paused = True
            scene.open_settings()
            ticks = b.match.phase_timer
            frames(20)
            self.assertNotEqual(b.match.phase_timer, ticks)
            scene.draw(scene.app.canvas)
            scene.show_overlay(None)
            scene.paused = False

        # The guest knocks the host out and wins.
        host.match.rounds_to_win = 1
        x, y = face_off(host.match)
        x.health = 6
        a.local_input = lambda player: sim.PUNCH
        _wait(lambda: frames() or b.match.phase == "match_over", 10)
        self.assertEqual((host.match.winner, b.match.winner), (1, 1))
        for scene in (host, a, b):
            scene.over_frames = 80
            scene.draw(scene.app.canvas)

        # Next match: the winner stays on, the spectator comes in, the host waits.
        a.local_input = lambda player: 0
        host.next_match()
        _wait(lambda: frames() or (a.you == 0 and b.you == 1))
        self.assertTrue(host.watching())
        self.assertEqual(host.labels(), ["PLAYER 2", "PLAYER 3"])
        host.draw(host_app.canvas)

        # Someone leaving mid-fight is replaced by a dummy; the room carries on.
        b_app.go(menus.MainMenu(b_app))
        _wait(lambda: frames() or host.room.people == 2)
        frames(2)
        self.assertIn(1, host.match.dummies)

        # Closing the room tells the others.
        host_app.go(menus.MainMenu(host_app))
        _wait(lambda: frames() or isinstance(a_app.scene, menus.Notice))

    def test_full_room_and_wrong_version_are_turned_away(self):
        host_app, (a_app, b_app), lobby_scene, frames = self.lan(clients=2, size=2)
        self.assertIsInstance(a_app.scene, lobby.ClientRoom)
        self.assertIsInstance(b_app.scene, menus.Notice)
        self.assertIn("full", b_app.scene.detail)
        room = lobby_scene.room
        lobby_scene.change_size(-1)  # cannot shrink below the people inside
        self.assertEqual(room.size, 2)
        stranger = net.Connector("127.0.0.1", room.server.port)
        connection = _wait(lambda: stranger.connection)
        connection.send({"t": "hello", "v": C.PROTOCOL_VERSION, "build": "00000000"})
        replies = []
        _wait(lambda: frames() or replies.extend(connection.poll()) or replies)
        self.assertEqual(replies[0]["t"], "reject")
        self.assertIn("Different game version", replies[0]["reason"])
        self.assertIn("UPDATE", replies[0]["reason"])
        connection.close()
        host_app.go(menus.MainMenu(host_app))

    def test_join_list_shows_mode_players_and_stage(self):
        host_app, _, lobby_scene, frames = self.lan(mode="spar", clients=0, size=6,
                                                     discovery=50797)
        lobby_scene.change_stage(2)
        finder = net.Finder(discovery_port=50797)
        self.addCleanup(finder.close)
        hosts = _wait(lambda: frames() or finder.poll())
        ip, port, details = hosts[0]
        self.assertEqual(port, lobby_scene.room.server.port)
        self.assertEqual((details["mode"], details["people"], details["room"], details["stage"]),
                         ("SPAR", 1, 6, "ISLAND"))
        self.assertEqual(lobby.JoinScreen.describe(ip, details),
                         f"{ip}   SPAR   1/6 players   ISLAND")
        self.assertEqual(details["build"], __import__("game.version", fromlist=["BUILD"]).BUILD)
        self.assertIn("FULL", lobby.JoinScreen.describe(ip, dict(details, people=6)))
        self.assertNotIn("UPDATE", lobby.JoinScreen.describe(ip, details))
        self.assertIn("UPDATE NEEDED",
                      lobby.JoinScreen.describe(ip, dict(details, build="ffffffff")))
        host_app.go(menus.MainMenu(host_app))

    def test_spar_alone_with_dummies(self):
        app = self.make_app()
        lobby_scene = lobby.RoomLobby(app, "spar", net.HostServer(port=0, discovery_port=0))
        app.go(lobby_scene)
        lobby_scene.start()
        self.assertIs(app.scene, lobby_scene)  # nobody to fight yet
        lobby_scene.change_dummies(1)
        lobby_scene.change_dummies(1)
        lobby_scene.start()
        host = app.scene
        self.assertIsInstance(host, fight.HostFight)
        self.assertEqual((len(host.match.fighters), host.match.dummies), (3, {1, 2}))
        self.assertEqual(host.labels(), ["HOST (YOU)", "DUMMY", "DUMMY"])
        for _ in range(5):
            app.frame()
        host.rotate()
        app.frame()
        app.go(menus.MainMenu(app))


class Rooms(unittest.TestCase):
    """The room's rules for who fights next, without any network."""

    def room(self, people, fighters=2):
        room_ = __import__("game.room", fromlist=["Room"]).Room(None, "match", fighters=fighters,
                                                               size=8)
        for n in range(1, people):
            member = __import__("game.room", fromlist=["Member"]).Member(n, f"P{n + 1}")
            room_.members.append(member)
            room_.queue.append(n)
        return room_

    def test_winner_stays_waiting_come_in_losers_queue(self):
        room = self.room(5)
        room.new_match()
        self.assertEqual(room.lineup, [0, 1])
        room.rotate(winner_index=1)
        self.assertEqual(room.queue, [1, 2, 3, 4, 0])
        room.new_match()
        self.assertEqual(room.lineup, [1, 2])

    def test_three_fighters_and_a_draw(self):
        room = self.room(4, fighters=3)
        match = room.new_match()
        self.assertEqual((len(match.fighters), room.lineup), (3, [0, 1, 2]))
        room.rotate(None)  # a draw: the waiting player comes in first
        self.assertEqual(room.queue, [3, 0, 1, 2])

    def test_never_more_than_four_fighters(self):
        room = self.room(3, fighters=3)
        room.mode, room.dummies = "spar", 3
        match = room.new_match()
        self.assertEqual((len(match.fighters), match.dummies), (4, {3}))


class Crowds(unittest.TestCase):
    """Fights with three and four fighters."""

    def test_last_one_standing_wins_the_round(self):
        match = fighting_match(0, fighters=3, rounds_to_win=1)
        a, b, c = match.fighters
        b.health = c.health = 0
        b.state = c.state = "ko"
        run(match, 1)
        self.assertEqual((match.phase, match.round_winner), ("round_over", 0))
        run(match, C.ROUND_OVER_FRAMES + 1)
        self.assertEqual((match.phase, match.winner), ("match_over", 0))

    def test_everyone_can_hit_everyone(self):
        match = fighting_match(0, fighters=4)
        a, b, c, d = match.fighters
        a.x, b.x, c.x, d.x = 300.0, 344.0, 150.0, 500.0
        run(match, 20, sim.PUNCH)
        self.assertLess(b.health, C.MAX_HEALTH)
        self.assertEqual((c.health, d.health), (C.MAX_HEALTH, C.MAX_HEALTH))
        # Fighters face whoever is nearest.
        self.assertEqual(c.facing, 1)
        self.assertEqual(d.facing, -1)

    def test_spar_counts_knockouts_and_brings_fighters_back(self):
        match = sim.Match(0, fighters=3, mode="spar", dummies=(2,))
        a, b, c = match.fighters
        a.x, b.x = 300.0, 344.0
        b.health = 1
        run(match, 20, sim.PUNCH)
        self.assertEqual((b.state, a.kos), ("ko", 1))
        run(match, C.RESPAWN_FRAMES + 2)
        self.assertEqual((b.state, b.health), ("idle", C.MAX_HEALTH))
        self.assertGreater(b.safe, 0)
        self.assertEqual((match.phase, match.round_seconds), ("fight", 0))

    def test_dummies_ignore_input(self):
        match = sim.Match(0, fighters=2, mode="spar", dummies=(1,))
        start = match.fighters[1].x
        run(match, 30, 0, sim.LEFT)
        self.assertEqual(match.fighters[1].x, start)

    def test_four_fighter_snapshot_and_drawing(self):
        match = fighting_match(2, fighters=4)
        match.fighters[3].kos = 2
        copy = sim.Match()
        copy.apply_snapshot(json.loads(json.dumps(match.snapshot())))
        self.assertEqual((len(copy.fighters), copy.fighters[3].kos), (4, 2))
        bad = match.snapshot()
        bad["winner"] = 7
        with self.assertRaises(ValueError):
            copy.apply_snapshot(bad)
        pygame.init()
        view = render.MatchView(__import__("game.sprites", fromlist=["SpriteSet"]).SpriteSet())
        canvas = pygame.Surface((C.WIDTH, C.HEIGHT))
        view.draw(canvas, match, ["A", "B", "C", "D"])
        spar = sim.Match(1, fighters=3, mode="spar", dummies=(2,))
        view.draw(canvas, spar, ["A", "B", "DUMMY"])


if __name__ == "__main__":
    unittest.main()
